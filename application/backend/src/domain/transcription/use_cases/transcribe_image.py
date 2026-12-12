from domain.transcription.errors import EmptyImage, ImageTooLarge, UnsupportedImageType
from domain.transcription.limits import MAX_IMAGE_BYTES, SUPPORTED_MIME_TYPES
from domain.transcription.ports.text_recognizer import TextRecognizer


class TranscribeImage:
    """画像 1 枚を検証し、文字起こしした本文を返す。"""

    def __init__(self, recognizer: TextRecognizer) -> None:
        self._recognizer = recognizer

    async def execute(self, image: bytes, mime_type: str) -> str:
        normalized = mime_type.split(";", 1)[0].strip().lower()
        if normalized not in SUPPORTED_MIME_TYPES:
            raise UnsupportedImageType(normalized)
        if not image:
            raise EmptyImage()
        if len(image) > MAX_IMAGE_BYTES:
            raise ImageTooLarge()
        return await self._recognizer.recognize(image, normalized)
