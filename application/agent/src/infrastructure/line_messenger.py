import asyncio

from linebot.v3.messaging import (
    ApiClient,
    Configuration,
    MessagingApi,
    ReplyMessageRequest,
    TextMessage,
)
from linebot.v3.messaging.exceptions import ApiException

from domain.chat.ports.messenger import ReplyRejected


class LineMessenger:
    def __init__(self, access_token: str) -> None:
        self.config = Configuration(access_token=access_token)

    async def reply(self, token: str, text: str) -> None:
        try:
            await asyncio.to_thread(self._send, token, text)
        except ApiException as exc:
            if exc.status in (400, 401, 403, 404, 413):
                raise ReplyRejected from None
            raise

    def _send(self, token: str, text: str) -> None:
        # LINE の上限は UTF-16 で 5000 単位。
        encoded = text.encode("utf-16-le")
        if len(encoded) > 10000:
            text = encoded[:9998].decode("utf-16-le", errors="ignore") + "…"
        with ApiClient(self.config) as client:
            MessagingApi(client).reply_message(
                ReplyMessageRequest(
                    replyToken=token, messages=[TextMessage(text=text)]
                ),
                _request_timeout=5.0,
            )
