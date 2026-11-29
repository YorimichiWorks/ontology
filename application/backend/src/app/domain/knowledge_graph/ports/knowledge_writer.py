from collections.abc import Sequence
from typing import Protocol

from app.domain.knowledge_graph.entities.note import Note
from app.domain.knowledge_graph.entities.source import Source


class KnowledgeWriter(Protocol):
    def save(self, sources: Sequence[Source], notes: Sequence[Note]) -> None:
        """追加または更新する。同じ内容を繰り返し保存しても重複しない。"""
        ...
