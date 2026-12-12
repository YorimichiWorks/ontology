from typing import Protocol


class TextRecognizer(Protocol):
    async def recognize(self, image: bytes, mime_type: str) -> str:
        """画像から読み取った本文を、読む順に連結して返す。

        利用上限に達した場合は RecognitionRateLimited、
        それ以外の失敗は RecognitionFailed を送出する。
        """
        ...
