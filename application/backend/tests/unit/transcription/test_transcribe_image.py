import asyncio

import pytest

from domain.transcription.errors import (
    EmptyImage,
    ImageTooLarge,
    RecognitionFailed,
    RecognitionRateLimited,
    UnsupportedImageType,
)
from domain.transcription.limits import MAX_IMAGE_BYTES
from domain.transcription.use_cases.transcribe_image import TranscribeImage


class FakeRecognizer:
    def __init__(self, text: str = "認識した本文", error: Exception | None = None) -> None:
        self.text = text
        self.error = error
        self.calls: list[tuple[bytes, str]] = []

    async def recognize(self, image: bytes, mime_type: str) -> str:
        self.calls.append((image, mime_type))
        if self.error is not None:
            raise self.error
        return self.text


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
