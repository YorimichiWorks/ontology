from dataclasses import dataclass

from app.domain.knowledge_graph.errors import InvalidKnowledgeError


@dataclass(frozen=True)
class Source:
    id: str
    title: str
    kind: str
    body: str
    url: str | None = None

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.title.strip():
            raise InvalidKnowledgeError("Source requires id and title")
