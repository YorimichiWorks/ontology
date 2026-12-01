from domain.knowledge_graph.errors import InvalidKnowledgeError
from domain.knowledge_graph.limits import MAX_ID_LENGTH, MAX_KIND_LENGTH, MAX_TITLE_LENGTH
from domain.knowledge_graph.utils.check_limit import check_limit


def check_knowledge_id(id: str) -> None:
    if not id.strip():
        raise InvalidKnowledgeError("id must not be blank")
    check_limit("id", id, MAX_ID_LENGTH)


def build_update_changes(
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
