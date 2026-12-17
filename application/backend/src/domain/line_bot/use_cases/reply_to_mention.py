import asyncio

import structlog

from domain.knowledge_graph.limits import MAX_SEARCH_NAME_LENGTH
from domain.line_bot.entities.knowledge_hit import KnowledgeHit
from domain.line_bot.ports.knowledge_finder import KnowledgeFinder
from domain.line_bot.ports.message_replier import MessageReplier

logger = structlog.get_logger(__name__)

MAX_HITS = 5
# 抜粋の最大文字数。LINE の1通(5000文字)に収める。
MAX_EXCERPT_LENGTH = 100
EMPTY_KEYWORD_TEXT = "検索したい言葉をメンションと一緒に送ってください。"
TOO_LONG_TEXT = f"検索語は{MAX_SEARCH_NAME_LENGTH}文字以内にしてください。"
NOT_FOUND_TEXT = "該当するナレッジは見つかりませんでした。"
SEARCH_FAILED_TEXT = "検索に失敗しました。時間をおいて、もう一度お試しください。"


def _format_hit(index: int, hit: KnowledgeHit) -> str:
    line = f"{index}. [{hit.kind}] {hit.title}"
    excerpt = " ".join(hit.excerpt.split())
    if not excerpt:
        return line
    if len(excerpt) > MAX_EXCERPT_LENGTH:
        excerpt = excerpt[:MAX_EXCERPT_LENGTH] + "…"
    return f"{line}\n{excerpt}"


class ReplyToMention:
    """ボットへのメンションの本文でナレッジを検索し、結果を返信する。"""

    def __init__(self, replier: MessageReplier, finder: KnowledgeFinder) -> None:
        self._replier = replier
        self._finder = finder

    async def execute(self, reply_token: str, keyword: str) -> None:
        await self._replier.reply(reply_token, await self._build_reply(keyword.strip()))

    async def _build_reply(self, keyword: str) -> str:
        if not keyword:
            return EMPTY_KEYWORD_TEXT
        if len(keyword) > MAX_SEARCH_NAME_LENGTH:
            return TOO_LONG_TEXT
        try:
            # DB への問い合わせは同期処理のため、イベントループを塞がないようにする。
            hits = await asyncio.to_thread(self._finder.find, keyword, MAX_HITS)
        except Exception:
            # 検索語はメッセージの本文のため、ログには出さない。
            logger.exception("line_mention_search_failed")
            return SEARCH_FAILED_TEXT
        if not hits:
            return NOT_FOUND_TEXT
        return "\n\n".join(_format_hit(i, hit) for i, hit in enumerate(hits, start=1))
