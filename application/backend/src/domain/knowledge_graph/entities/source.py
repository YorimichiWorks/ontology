from dataclasses import dataclass

from domain.knowledge_graph.errors import InvalidKnowledgeError


@dataclass(frozen=True)
class Source:
    id: str
    title: str
    kind: str
    body: str
    url: str | None = None

    def __post_init__(self) -> None:
        required = (self.id, self.title, self.kind, self.body)
        if any(not value.strip() for value in required):
            raise InvalidKnowledgeError("Source requires id, title, kind and body")
