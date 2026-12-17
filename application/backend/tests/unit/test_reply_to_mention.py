import asyncio

import pytest

from domain.line_bot.errors import ReplyFailed
from domain.line_bot.use_cases.reply_to_mention import FIXED_REPLY_TEXT, ReplyToMention


class _InMemoryReplier:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    async def reply(self, reply_token: str, text: str) -> None:
        self.sent.append((reply_token, text))


class _FailingReplier:
    async def reply(self, reply_token: str, text: str) -> None:
        raise ReplyFailed


def test_replies_fixed_text_with_given_reply_token():
    replier = _InMemoryReplier()
    asyncio.run(ReplyToMention(replier).execute("token"))
    assert replier.sent == [("token", FIXED_REPLY_TEXT)]


def test_propagates_reply_failure():
    with pytest.raises(ReplyFailed):
        asyncio.run(ReplyToMention(_FailingReplier()).execute("token"))
