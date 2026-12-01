from dataclasses import dataclass

from domain.knowledge_graph.errors import InvalidKnowledgeError
from domain.knowledge_graph.limits import (
    MAX_ID_LENGTH,
    MAX_KIND_LENGTH,
    MAX_SOURCE_BODY_LENGTH,
    MAX_TITLE_LENGTH,
    MAX_URL_LENGTH,
)
from domain.knowledge_graph.utils.check_limit import check_limit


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
        check_limit("Source id", self.id, MAX_ID_LENGTH)
        check_limit("Source title", self.title, MAX_TITLE_LENGTH)
        check_limit("Source kind", self.kind, MAX_KIND_LENGTH)
        check_limit("Source body", self.body, MAX_SOURCE_BODY_LENGTH)
        check_limit("Source url", self.url or "", MAX_URL_LENGTH)
