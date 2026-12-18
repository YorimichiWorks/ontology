from typing import Protocol


class ReplyRejected(Exception):
    """同じ内容での再試行が無効な送信エラー。"""


class Messenger(Protocol):
    async def reply(self, token: str, text: str) -> None: ...
