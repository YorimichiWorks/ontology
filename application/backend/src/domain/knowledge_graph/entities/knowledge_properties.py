from domain.knowledge_graph.errors import InvalidKnowledgeError
from domain.knowledge_graph.limits import MAX_ID_LENGTH, MAX_KIND_LENGTH, MAX_TITLE_LENGTH
from domain.knowledge_graph.utils.check_limit import check_limit

TITLE_AND_KIND_LIMITS = {"title": MAX_TITLE_LENGTH, "kind": MAX_KIND_LENGTH}


def check_required_text(field: str, value: str, limit: int) -> None:
    if not value.strip():
        raise InvalidKnowledgeError(f"{field} must not be blank")
    check_limit(field, value, limit)


def check_knowledge_id(id: str) -> None:
    check_required_text("id", id, MAX_ID_LENGTH)


def check_text_properties(label: str, values: dict[str, str], limits: dict[str, int]) -> None:
    for field, value in values.items():
        check_required_text(f"{label} {field}", value, limits[field])


def build_text_changes(
    label: str,
    limits: dict[str, int],
    title: str | None,
    kind: str | None,
    body: str | None = None,
) -> dict[str, str | None]:
    values = {
        field: value
        for field, value in (("title", title), ("kind", kind), ("body", body))
        if value is not None
    }
    check_text_properties(label, values, limits)
    return {field: value if field == "body" else value.strip() for field, value in values.items()}
