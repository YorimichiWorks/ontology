from domain.knowledge_graph.errors import InvalidKnowledgeError
from domain.knowledge_graph.limits import (
    MAX_ID_LENGTH,
    MAX_KIND_LENGTH,
    MAX_NOTE_BODY_LENGTH,
    MAX_SOURCE_BODY_LENGTH,
    MAX_TITLE_LENGTH,
    MAX_URL_LENGTH,
)
from domain.knowledge_graph.ports.knowledge_editor import KnowledgeEditor
from domain.knowledge_graph.utils.check_limit import check_limit


class EditKnowledge:
    def __init__(self, editor: KnowledgeEditor) -> None:
        self._editor = editor

    def update_note(self, id: str, title: str | None, kind: str | None, body: str | None) -> None:
        _check_id(id)
        self._editor.update("Note", id, _changes(title, kind, body, MAX_NOTE_BODY_LENGTH))

    def update_source(
        self, id: str, title: str | None, kind: str | None, body: str | None, url: str | None
    ) -> None:
        _check_id(id)
        changes = _changes(title, kind, body, MAX_SOURCE_BODY_LENGTH)
        if url is not None:
            check_limit("url", url, MAX_URL_LENGTH)
            changes["url"] = url.strip() or None
        self._editor.update("Source", id, changes)

    def delete_note(self, id: str) -> None:
        _check_id(id)
        self._editor.delete_note(id)

    def delete_source(self, id: str, force: bool = False) -> None:
        _check_id(id)
        self._editor.delete_source(id, force)


def _check_id(id: str) -> None:
    if not id.strip():
        raise InvalidKnowledgeError("id must not be blank")
    check_limit("id", id, MAX_ID_LENGTH)


def _changes(
    title: str | None, kind: str | None, body: str | None, body_limit: int
) -> dict[str, str | None]:
    changes: dict[str, str | None] = {}
    for field, value, limit in (
        ("title", title, MAX_TITLE_LENGTH),
        ("kind", kind, MAX_KIND_LENGTH),
        ("body", body, body_limit),
    ):
        if value is None:
            continue
        if not value.strip():
            raise InvalidKnowledgeError(f"{field} must not be blank")
        check_limit(field, value, limit)
        changes[field] = value if field == "body" else value.strip()
    return changes
