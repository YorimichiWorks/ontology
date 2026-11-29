from typing import Protocol

from app.domain.knowledge_graph.entities.note import Note
from app.domain.knowledge_graph.entities.source import Source


class KnowledgeLoader(Protocol):
    def load(self) -> tuple[list[Source], list[Note]]: ...
