import hashlib
from contextlib import suppress

from domain.transcription.errors import (
    ArchiveFailed,
    EmptyImage,
    ImageTooLarge,
    UnsupportedImageType,
)
from domain.transcription.limits import MAX_IMAGE_BYTES, SUPPORTED_MIME_TYPES
from domain.transcription.ports.recognition_archive import RecognitionArchive
from domain.transcription.ports.text_recognizer import TextRecognizer


class TranscribeImage:
    """画像 1 枚を検証し、文字起こしした本文を返す。

    archive を渡すと、認識結果の JSON を保存する。保存の失敗は文字起こしの
    失敗にしない。
    """

    def __init__(
        self, recognizer: TextRecognizer, archive: RecognitionArchive | None = None
    ) -> None:
        self._recognizer = recognizer
        self._archive = archive

    async def execute(self, image: bytes, mime_type: str) -> str:
        normalized = mime_type.split(";", 1)[0].strip().lower()
        if normalized not in SUPPORTED_MIME_TYPES:
            raise UnsupportedImageType(normalized)
        if not image:
            raise EmptyImage()
        if len(image) > MAX_IMAGE_BYTES:
            raise ImageTooLarge()
        result = await self._recognizer.recognize(image, normalized)
        if self._archive is not None and result.raw_json is not None:
            with suppress(ArchiveFailed):
                await self._archive.save(hashlib.sha256(image).hexdigest(), result.raw_json)
        return result.text
