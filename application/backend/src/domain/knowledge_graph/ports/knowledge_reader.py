from typing import Protocol

from domain.knowledge_graph.entities.note_detail import NoteDetail
from domain.knowledge_graph.entities.source_detail import SourceDetail


class KnowledgeReader(Protocol):
    def get_note(self, id: str) -> NoteDetail | None:
        """ノートを返す。存在しなければ None。"""
        ...

    def get_source(self, id: str) -> SourceDetail | None:
        """資料を返す。存在しなければ None。"""
        ...
