import asyncio
import json
from types import SimpleNamespace

import pytest
from google.api_core import exceptions as gcp_exceptions
from google.cloud import documentai_v1 as documentai

from domain.transcription.errors import RecognitionFailed, RecognitionRateLimited
from infrastructure.document_ai_recognizer import DocumentAiRecognizer


class FakeClient:
    def __init__(self, outcome) -> None:
        self.outcome = outcome
        self.requests = []
        self.kwargs = []
        self.release = None

    async def process_document(self, request, **kwargs):
        self.requests.append(request)
        self.kwargs.append(kwargs)
        if self.release is not None:
            await self.release.wait()
        if isinstance(self.outcome, Exception):
            raise self.outcome
        document = self.outcome
        if isinstance(document, str):
            document = documentai.Document(text=document)
        return SimpleNamespace(document=document)


def _recognizer(client: FakeClient, max_concurrency: int = 8) -> DocumentAiRecognizer:
    recognizer = DocumentAiRecognizer("proj", "us", "proc-1", 30, max_concurrency)
    recognizer._client = client
    return recognizer


def test_sends_raw_document_with_japanese_hint_and_no_retry():
    client = FakeClient("本文")

    result = asyncio.run(_recognizer(client).recognize(b"img", "image/png"))

    assert result.text == "本文"
    request = client.requests[0]
    assert request.name == "projects/proj/locations/us/processors/proc-1"
    assert request.raw_document.content == b"img"
    assert request.raw_document.mime_type == "image/png"
    assert list(request.process_options.ocr_config.hints.language_hints) == ["ja"]
    assert client.kwargs[0] == {"retry": None, "timeout": 30}


def test_maps_resource_exhausted_to_rate_limited():
    client = FakeClient(gcp_exceptions.ResourceExhausted("quota"))

    with pytest.raises(RecognitionRateLimited):
        asyncio.run(_recognizer(client).recognize(b"img", "image/png"))


@pytest.mark.parametrize(
    "error",
    [gcp_exceptions.DeadlineExceeded("slow"), gcp_exceptions.InvalidArgument("bad"), OSError()],
)
def test_maps_other_errors_to_failed(error):
    with pytest.raises(RecognitionFailed):
        asyncio.run(_recognizer(FakeClient(error)).recognize(b"img", "image/png"))


def test_rejects_when_concurrency_limit_is_reached_and_recovers():
    async def scenario():
        client = FakeClient("本文")
        client.release = asyncio.Event()
        recognizer = _recognizer(client, max_concurrency=1)

        first = asyncio.create_task(recognizer.recognize(b"a", "image/png"))
        await asyncio.sleep(0)
        with pytest.raises(RecognitionRateLimited):
            await recognizer.recognize(b"b", "image/png")
        client.release.set()
        await first
        return await recognizer.recognize(b"c", "image/png")

    assert asyncio.run(scenario()).text == "本文"


def test_releases_slot_after_failure():
    recognizer = _recognizer(FakeClient(OSError()), max_concurrency=1)

    for _ in range(2):
        with pytest.raises(RecognitionFailed):
            asyncio.run(recognizer.recognize(b"img", "image/png"))


def test_raw_json_keeps_layout_and_drops_images():
    document = documentai.Document(
        text="本文",
        content=b"input-image",
        pages=[
            documentai.Document.Page(
                page_number=1,
                image=documentai.Document.Page.Image(content=b"page-image"),
                layout=documentai.Document.Page.Layout(confidence=0.5),
            )
        ],
    )

    result = asyncio.run(_recognizer(FakeClient(document)).recognize(b"img", "image/png"))

    saved = json.loads(result.raw_json)
    assert saved["text"] == "本文"
    assert saved["pages"][0]["layout"]["confidence"] == 0.5
    assert "image" not in saved["pages"][0]
    assert "content" not in saved


def test_raw_json_keeps_japanese_unescaped():
    result = asyncio.run(_recognizer(FakeClient("はじめに")).recognize(b"img", "image/png"))

    assert "はじめに".encode() in result.raw_json
