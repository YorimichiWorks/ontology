from typing import Protocol

from domain.knowledge_graph.entities.knowledge_summary import KnowledgeSummary
from domain.knowledge_graph.entities.tag_count import TagCount


class KnowledgeLister(Protocol):
    def list_tags(self) -> list[TagCount]:
        """すべてのタグを、ノートの件数が多い順、名前の順に返す。"""
        ...

    def list_notes(
        self, tag: str | None, kind: str | None, limit: int, offset: int
    ) -> list[KnowledgeSummary]:
        """条件に一致するノートを、更新日時の新しい順に返す。"""
        ...

    def list_sources(self, kind: str | None, limit: int, offset: int) -> list[KnowledgeSummary]:
        """条件に一致する資料を、更新日時の新しい順に返す。"""
        ...
