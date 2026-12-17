import asyncio

import pytest
import requests

from domain.line_bot.errors import ReplyFailed
from infrastructure.line_message_replier import LineMessageReplier


class _FakeSession:
    """ネットワークに接続せず、送信した内容を記録する。"""

    def __init__(self, status_code: int = 200, error: Exception | None = None) -> None:
        self.status_code = status_code
        self.error = error
        self.requests: list[dict] = []

    def post(self, url: str, **kwargs) -> requests.Response:
        self.requests.append({"url": url, **kwargs})
        if self.error is not None:
            raise self.error
        response = requests.Response()
        response.status_code = self.status_code
        return response


def test_posts_text_message_to_reply_api():
    session = _FakeSession()
    asyncio.run(LineMessageReplier("access-token", session).reply("token", "hello"))
    sent = session.requests[0]
    assert sent["url"] == "https://api.line.me/v2/bot/message/reply"
    assert sent["headers"] == {"Authorization": "Bearer access-token"}
    assert sent["json"] == {
        "replyToken": "token",
        "messages": [{"type": "text", "text": "hello"}],
    }
    assert sent["timeout"] > 0


def test_raises_reply_failed_on_error_status():
    replier = LineMessageReplier("t", _FakeSession(status_code=400))
    with pytest.raises(ReplyFailed):
        asyncio.run(replier.reply("token", "hello"))


def test_raises_reply_failed_on_timeout():
    replier = LineMessageReplier("t", _FakeSession(error=requests.Timeout("secret detail")))
    with pytest.raises(ReplyFailed) as info:
        asyncio.run(replier.reply("token", "hello"))
    assert info.value.__cause__ is None
