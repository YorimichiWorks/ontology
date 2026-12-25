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
class NoteUpdate:
    """更新の指定内容。検証前の値で、None の項目は変更しない。

    リレーションは、一覧を指定した種類は置き換え、add_* と remove_* は差分として適用する。
    """

    title: str | None = None
    kind: str | None = None
    body: str | None = None
    references: Sequence[Reference] | None = None
    tags: Sequence[str] | None = None
    related_notes: Sequence[str] | None = None
    add_references: Sequence[Reference] | None = None
    remove_references: Sequence[str] | None = None
    add_tags: Sequence[str] | None = None
    remove_tags: Sequence[str] | None = None
    add_related_notes: Sequence[str] | None = None
    remove_related_notes: Sequence[str] | None = None


@dataclass(frozen=True)
class NoteLinkChanges:
    """種類ごとに None は変更なし、空タプルは全件削除、それ以外は全件置換。

    add_* と remove_* は、現在の一覧に対する差分。同じ種類では置換と併用できない。
    remove_reference_source_ids は、その資料への参照を location に関係なく削除する。
    """

    references: tuple[Reference, ...] | None = None
    tags: tuple[str, ...] | None = None
    related_notes: tuple[str, ...] | None = None
    add_references: tuple[Reference, ...] = ()
    remove_reference_source_ids: tuple[str, ...] = ()
    add_tags: tuple[str, ...] = ()
    remove_tags: tuple[str, ...] = ()
    add_related_notes: tuple[str, ...] = ()
    remove_related_notes: tuple[str, ...] = ()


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
    def build_link_changes(id: str, update: NoteUpdate) -> NoteLinkChanges:
        """指定されたリレーション項目を整えて検証し、置換と差分の値を返す。"""
        references, tags, related_notes = update.references, update.tags, update.related_notes
        add_references = update.add_references or ()
        remove_references = update.remove_references or ()
        add_tags = update.add_tags or ()
        remove_tags = update.remove_tags or ()
        add_related_notes = update.add_related_notes or ()
        remove_related_notes = update.remove_related_notes or ()
        _check_no_mixed_modes(
            id,
            references=(references, add_references, remove_references),
            tags=(tags, add_tags, remove_tags),
            related_notes=(related_notes, add_related_notes, remove_related_notes),
        )
        changes = NoteLinkChanges(
            references=tuple(dict.fromkeys(references)) if references is not None else None,
            tags=tuple(dict.fromkeys(tag.strip() for tag in tags)) if tags is not None else None,
            related_notes=tuple(dict.fromkeys(related_notes))
            if related_notes is not None
            else None,
            add_references=tuple(dict.fromkeys(add_references)),
            remove_reference_source_ids=tuple(dict.fromkeys(remove_references)),
            add_tags=tuple(dict.fromkeys(tag.strip() for tag in add_tags)),
            remove_tags=tuple(dict.fromkeys(tag.strip() for tag in remove_tags)),
            add_related_notes=tuple(dict.fromkeys(add_related_notes)),
            remove_related_notes=tuple(dict.fromkeys(remove_related_notes)),
        )
        _check_links(id, changes.references or (), changes.tags or (), changes.related_notes or ())
        _check_diff(id, changes)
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


def _check_no_mixed_modes(id: str, **kinds: tuple[Sequence | None, Sequence, Sequence]) -> None:
    for name, (replacement, added, removed) in kinds.items():
        if replacement is not None and (added or removed):
            raise InvalidKnowledgeError(
                f"{id}: {name} cannot be combined with add_{name} or remove_{name}"
            )


def _check_diff(id: str, changes: NoteLinkChanges) -> None:
    check_limit("Note add_references", changes.add_references, MAX_REFERENCES)
    check_limit("Note remove_references", changes.remove_reference_source_ids, MAX_REFERENCES)
    check_limit("Note add_tags", changes.add_tags, MAX_TAGS)
    check_limit("Note remove_tags", changes.remove_tags, MAX_TAGS)
    check_limit("Note add_related_notes", changes.add_related_notes, MAX_RELATED_NOTES)
    check_limit("Note remove_related_notes", changes.remove_related_notes, MAX_RELATED_NOTES)
    for source_id in changes.remove_reference_source_ids:
        check_limit("Note remove_references id", source_id, MAX_ID_LENGTH)
    for related in changes.remove_related_notes:
        check_limit("Note remove_related_notes id", related, MAX_ID_LENGTH)
    for tag in (*changes.add_tags, *changes.remove_tags):
        check_limit("Note tag", tag, MAX_TAG_LENGTH)
        if not tag:
            raise InvalidKnowledgeError(f"{id}: tag must not be blank")
    for related in changes.add_related_notes:
        check_limit("Note add_related_notes id", related, MAX_ID_LENGTH)
    if id in changes.add_related_notes:
        raise InvalidKnowledgeError(f"{id}: note cannot relate to itself")
    conflicts = (
        (
            "references",
            {r.source_id for r in changes.add_references}
            & set(changes.remove_reference_source_ids),
        ),
        ("tags", set(changes.add_tags) & set(changes.remove_tags)),
        ("related_notes", set(changes.add_related_notes) & set(changes.remove_related_notes)),
    )
    for name, both in conflicts:
        if both:
            raise InvalidKnowledgeError(f"{id}: {name} cannot be both added and removed")
