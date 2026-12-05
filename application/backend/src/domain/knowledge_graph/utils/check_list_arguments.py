from domain.knowledge_graph.errors import InvalidSearchError
from domain.knowledge_graph.limits import MAX_LIST_LIMIT, MAX_LIST_OFFSET


def check_page(limit: int, offset: int) -> None:
    if not 1 <= limit <= MAX_LIST_LIMIT:
        raise InvalidSearchError(f"limit must be between 1 and {MAX_LIST_LIMIT}")
    if not 0 <= offset <= MAX_LIST_OFFSET:
        raise InvalidSearchError(f"offset must be between 0 and {MAX_LIST_OFFSET}")


def normalize_filter(name: str, value: str | None, max_length: int) -> str | None:
    """絞り込みの値を、保存時と同じく前後の空白を除いて返す。"""
    if value is None:
        return None
    stripped = value.strip()
    if not stripped:
        raise InvalidSearchError(f"{name} must not be blank")
    if len(stripped) > max_length:
        raise InvalidSearchError(f"{name} exceeds the limit of {max_length}")
    return stripped
