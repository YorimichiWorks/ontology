import asyncio
import time

import requests
import structlog

from domain.line_bot.errors import ReplyFailed

logger = structlog.get_logger(__name__)

_REPLY_URL = "https://api.line.me/v2/bot/message/reply"
# 接続と応答のそれぞれを待つ上限(秒)
_TIMEOUT_SECONDS = 5


class LineMessageReplier:
    """LINE の Reply API でテキストを返信する。

    アクセストークン、返信トークン、本文はログに出さない。
    """

    def __init__(self, channel_access_token: str, session: requests.Session | None = None) -> None:
        self._headers = {"Authorization": f"Bearer {channel_access_token}"}
        self._session = session or requests.Session()

    async def reply(self, reply_token: str, text: str) -> None:
        started = time.monotonic()
        try:
            response = await asyncio.to_thread(self._post, reply_token, text)
        except requests.RequestException as e:
            logger.error("line_reply_failed", error_type=type(e).__name__)
            raise ReplyFailed from None
        elapsed_ms = round((time.monotonic() - started) * 1000)
        if response.status_code != 200:
            logger.error("line_reply_failed", status=response.status_code, elapsed_ms=elapsed_ms)
            raise ReplyFailed
        logger.info("line_reply_sent", elapsed_ms=elapsed_ms)

    def _post(self, reply_token: str, text: str) -> requests.Response:
        return self._session.post(
            _REPLY_URL,
            headers=self._headers,
            json={"replyToken": reply_token, "messages": [{"type": "text", "text": text}]},
            timeout=_TIMEOUT_SECONDS,
        )
