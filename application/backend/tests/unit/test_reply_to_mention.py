import asyncio

import pytest

from domain.line_bot.entities.knowledge_hit import KnowledgeHit
from domain.line_bot.errors import ReplyFailed
from domain.line_bot.use_cases.reply_to_mention import (
    EMPTY_KEYWORD_TEXT,
    MAX_EXCERPT_LENGTH,
    MAX_HITS,
    NOT_FOUND_TEXT,
    SEARCH_FAILED_TEXT,
    TOO_LONG_TEXT,
    ReplyToMention,
)


class _InMemoryReplier:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    async def reply(self, reply_token: str, text: str) -> None:
        self.sent.append((reply_token, text))


class _FailingReplier:
    async def reply(self, reply_token: str, text: str) -> None:
        raise ReplyFailed


class _InMemoryFinder:
    def __init__(self, hits: list[KnowledgeHit] | None = None, fail: bool = False) -> None:
        self.calls: list[tuple[str, int]] = []
        self._hits = hits or []
        self._fail = fail

    def find(self, keyword: str, limit: int) -> list[KnowledgeHit]:
        self.calls.append((keyword, limit))
        if self._fail:
            raise RuntimeError("db down")
        return self._hits


def _run(finder: _InMemoryFinder, keyword: str) -> list[tuple[str, str]]:
    replier = _InMemoryReplier()
    asyncio.run(ReplyToMention(replier, finder).execute("token", keyword))
    return replier.sent


def test_replies_hits_in_order_with_excerpt():
    finder = _InMemoryFinder([KnowledgeHit("ノート", "A", "本文\nA"), KnowledgeHit("タグ", "B")])
    assert _run(finder, "  検索 ") == [("token", "1. [ノート] A\n本文 A\n\n2. [タグ] B")]
    assert finder.calls == [("検索", MAX_HITS)]


def test_truncates_long_excerpt():
    sent = _run(_InMemoryFinder([KnowledgeHit("ノート", "A", "あ" * 500)]), "k")
    assert sent[0][1] == "1. [ノート] A\n" + "あ" * MAX_EXCERPT_LENGTH + "…"


def test_replies_not_found_without_hits():
    assert _run(_InMemoryFinder(), "k") == [("token", NOT_FOUND_TEXT)]


def test_blank_keyword_is_not_searched():
    finder = _InMemoryFinder()
    assert _run(finder, "  \n") == [("token", EMPTY_KEYWORD_TEXT)]
    assert finder.calls == []


def test_too_long_keyword_is_not_searched():
    finder = _InMemoryFinder()
    assert _run(finder, "a" * 201) == [("token", TOO_LONG_TEXT)]
    assert finder.calls == []


def test_replies_failure_text_when_search_fails():
    assert _run(_InMemoryFinder(fail=True), "k") == [("token", SEARCH_FAILED_TEXT)]


def test_propagates_reply_failure():
    with pytest.raises(ReplyFailed):
        asyncio.run(ReplyToMention(_FailingReplier(), _InMemoryFinder()).execute("t", "k"))
