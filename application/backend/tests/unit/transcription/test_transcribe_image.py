import asyncio
import hashlib
from contextlib import suppress

import pytest

from domain.transcription.entities.recognition_result import RecognitionResult
from domain.transcription.errors import (
    ArchiveFailed,
    EmptyImage,
    ImageTooLarge,
    RecognitionFailed,
    RecognitionRateLimited,
    UnsupportedImageType,
)
from domain.transcription.limits import MAX_IMAGE_BYTES
from domain.transcription.use_cases.transcribe_image import TranscribeImage


class FakeRecognizer:
    def __init__(
        self,
        text: str = "認識した本文",
        error: Exception | None = None,
        raw_json: bytes | None = b"{}",
    ) -> None:
        self.text = text
        self.raw_json = raw_json
        self.error = error
        self.calls: list[tuple[bytes, str]] = []

    async def recognize(self, image: bytes, mime_type: str) -> RecognitionResult:
        self.calls.append((image, mime_type))
        if self.error is not None:
            raise self.error
        return RecognitionResult(text=self.text, raw_json=self.raw_json)


class FakeArchive:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.saved: list[tuple[str, bytes]] = []

    async def save(self, image_sha256: str, raw_json: bytes) -> None:
        if self.error is not None:
            raise self.error
        self.saved.append((image_sha256, raw_json))


def _execute(recognizer: FakeRecognizer, image: bytes, mime_type: str) -> str:
    return asyncio.run(TranscribeImage(recognizer).execute(image, mime_type))


@pytest.mark.parametrize("mime_type", ["image/png", "image/jpeg", "image/webp"])
def test_returns_recognized_text(mime_type):
    recognizer = FakeRecognizer()

    assert _execute(recognizer, b"img", mime_type) == "認識した本文"
    assert recognizer.calls == [(b"img", mime_type)]


def test_normalizes_mime_type_before_recognizing():
    recognizer = FakeRecognizer()

    _execute(recognizer, b"img", "Image/PNG; charset=binary")

    assert recognizer.calls == [(b"img", "image/png")]


@pytest.mark.parametrize("mime_type", ["image/heic", "application/pdf", "image/gif", ""])
def test_rejects_unsupported_type_without_calling_recognizer(mime_type):
    recognizer = FakeRecognizer()

    with pytest.raises(UnsupportedImageType):
        _execute(recognizer, b"img", mime_type)
    assert recognizer.calls == []


def test_rejects_empty_image():
    recognizer = FakeRecognizer()

    with pytest.raises(EmptyImage):
        _execute(recognizer, b"", "image/png")
    assert recognizer.calls == []


def test_accepts_image_at_limit_and_rejects_above():
    recognizer = FakeRecognizer()

    _execute(recognizer, b"a" * MAX_IMAGE_BYTES, "image/png")
    with pytest.raises(ImageTooLarge):
        _execute(recognizer, b"a" * (MAX_IMAGE_BYTES + 1), "image/png")
    assert len(recognizer.calls) == 1


@pytest.mark.parametrize("error", [RecognitionFailed("x"), RecognitionRateLimited("x")])
def test_propagates_recognition_errors(error):
    with pytest.raises(type(error)):
        _execute(FakeRecognizer(error=error), b"img", "image/png")


def test_archives_raw_json_under_image_digest():
    archive = FakeArchive()
    use_case = TranscribeImage(FakeRecognizer(raw_json=b'{"text": "a"}'), archive)

    asyncio.run(use_case.execute(b"img", "image/png"))

    assert archive.saved == [(hashlib.sha256(b"img").hexdigest(), b'{"text": "a"}')]


def test_returns_text_when_archiving_fails():
    use_case = TranscribeImage(FakeRecognizer(), FakeArchive(error=ArchiveFailed("x")))

    assert asyncio.run(use_case.execute(b"img", "image/png")) == "認識した本文"


@pytest.mark.parametrize(
    "recognizer",
    [FakeRecognizer(error=RecognitionFailed("x")), FakeRecognizer(raw_json=None)],
)
def test_archives_nothing_without_recognition_json(recognizer):
    archive = FakeArchive()

    with suppress(RecognitionFailed):
        asyncio.run(TranscribeImage(recognizer, archive).execute(b"img", "image/png"))

    assert archive.saved == []
