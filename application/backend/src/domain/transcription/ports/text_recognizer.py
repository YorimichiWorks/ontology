from typing import Protocol

from domain.transcription.entities.recognition_result import RecognitionResult


class TextRecognizer(Protocol):
    async def recognize(self, image: bytes, mime_type: str) -> RecognitionResult:
        """画像を文字認識し、本文と応答の JSON を返す。

        利用上限に達した場合は RecognitionRateLimited、
        それ以外の失敗は RecognitionFailed を送出する。
        """
        ...
