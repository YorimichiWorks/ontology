from dataclasses import dataclass

from domain.knowledge_graph.errors import InvalidKnowledgeError


@dataclass(frozen=True)
class Reference:
    source_id: str
    location: str | None = None


@dataclass(frozen=True)
class Note:
    id: str
    title: str
    kind: str
    body: str
    references: tuple[Reference, ...] = ()
    tags: tuple[str, ...] = ()
    related_notes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        required = (self.id, self.title, self.kind, self.body)
        if any(not value.strip() for value in required):
            raise InvalidKnowledgeError("Note requires id, title, kind and body")
        if any(not tag.strip() for tag in self.tags):
            raise InvalidKnowledgeError(f"{self.id}: tag must not be blank")
        if self.id in self.related_notes:
            raise InvalidKnowledgeError(f"{self.id}: note cannot relate to itself")
