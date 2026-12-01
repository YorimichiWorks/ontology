from dataclasses import dataclass

from domain.knowledge_graph.entities.knowledge_properties import (
    TITLE_AND_KIND_LIMITS,
    build_text_changes,
    check_required_text,
    check_text_properties,
)
from domain.knowledge_graph.errors import InvalidKnowledgeError
from domain.knowledge_graph.limits import (
    MAX_ID_LENGTH,
    MAX_LOCATION_LENGTH,
    MAX_NOTE_BODY_LENGTH,
    MAX_REFERENCES,
    MAX_RELATED_NOTES,
    MAX_TAG_LENGTH,
    MAX_TAGS,
)
from domain.knowledge_graph.utils.check_limit import check_limit

_TEXT_LIMITS = {**TITLE_AND_KIND_LIMITS, "body": MAX_NOTE_BODY_LENGTH}


@dataclass(frozen=True)
class Reference:
    source_id: str
    location: str | None = None

    def __post_init__(self) -> None:
        check_limit("Reference source_id", self.source_id, MAX_ID_LENGTH)
        check_limit("Reference location", self.location or "", MAX_LOCATION_LENGTH)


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
        check_required_text("Note id", self.id, MAX_ID_LENGTH)
        check_text_properties(
            "Note", {"title": self.title, "kind": self.kind, "body": self.body}, _TEXT_LIMITS
        )
        check_limit("Note references", self.references, MAX_REFERENCES)
        check_limit("Note tags", self.tags, MAX_TAGS)
        check_limit("Note related_notes", self.related_notes, MAX_RELATED_NOTES)
        for tag in self.tags:
            check_limit("Note tag", tag, MAX_TAG_LENGTH)
        for related in self.related_notes:
            check_limit("Note related_notes id", related, MAX_ID_LENGTH)
        if any(not tag.strip() for tag in self.tags):
            raise InvalidKnowledgeError(f"{self.id}: tag must not be blank")
        if self.id in self.related_notes:
            raise InvalidKnowledgeError(f"{self.id}: note cannot relate to itself")

    @staticmethod
    def build_update_changes(
        title: str | None = None,
        kind: str | None = None,
        body: str | None = None,
    ) -> dict[str, str | None]:
        """指定された更新項目を検証し、保存する値を返す。"""
        return build_text_changes("Note", _TEXT_LIMITS, title, kind, body)
