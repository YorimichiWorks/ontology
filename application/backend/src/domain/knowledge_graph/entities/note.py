from collections.abc import Sequence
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
class NoteLinkChanges:
    """種類ごとに None は変更なし、空タプルは全件削除、それ以外は全件置換。"""

    references: tuple[Reference, ...] | None = None
    tags: tuple[str, ...] | None = None
    related_notes: tuple[str, ...] | None = None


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
        _check_links(self.id, self.references, self.tags, self.related_notes)

    @staticmethod
    def build_update_changes(
        title: str | None = None,
        kind: str | None = None,
        body: str | None = None,
    ) -> dict[str, str | None]:
        """指定された更新項目を検証し、保存する値を返す。"""
        return build_text_changes("Note", _TEXT_LIMITS, title, kind, body)

    @staticmethod
    def build_link_changes(
        id: str,
        references: Sequence[Reference] | None = None,
        tags: Sequence[str] | None = None,
        related_notes: Sequence[str] | None = None,
    ) -> NoteLinkChanges:
        """指定されたリレーション項目を整えて検証し、置き換える値を返す。"""
        changes = NoteLinkChanges(
            references=tuple(dict.fromkeys(references)) if references is not None else None,
            tags=tuple(dict.fromkeys(tag.strip() for tag in tags)) if tags is not None else None,
            related_notes=tuple(dict.fromkeys(related_notes))
            if related_notes is not None
            else None,
        )
        _check_links(id, changes.references or (), changes.tags or (), changes.related_notes or ())
        return changes


def _check_links(
    id: str,
    references: Sequence[Reference],
    tags: Sequence[str],
    related_notes: Sequence[str],
) -> None:
    check_limit("Note references", references, MAX_REFERENCES)
    check_limit("Note tags", tags, MAX_TAGS)
    check_limit("Note related_notes", related_notes, MAX_RELATED_NOTES)
    for tag in tags:
        check_limit("Note tag", tag, MAX_TAG_LENGTH)
    for related in related_notes:
        check_limit("Note related_notes id", related, MAX_ID_LENGTH)
    if any(not tag.strip() for tag in tags):
        raise InvalidKnowledgeError(f"{id}: tag must not be blank")
    if id in related_notes:
        raise InvalidKnowledgeError(f"{id}: note cannot relate to itself")
