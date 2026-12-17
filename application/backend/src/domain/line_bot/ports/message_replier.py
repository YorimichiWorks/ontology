from typing import Protocol


class MessageReplier(Protocol):
    async def reply(self, reply_token: str, text: str) -> None:
        """返信トークンに対して、テキストのメッセージを返信する。

        失敗した場合は ReplyFailed を送出する。
        """
        ...
