from typing import Protocol

from domain.line_bot.entities.knowledge_hit import KnowledgeHit


class KnowledgeFinder(Protocol):
    def find(self, keyword: str, limit: int) -> list[KnowledgeHit]:
        """検索語との関連度が高い順に、ナレッジを最大 limit 件返す。"""
        ...
