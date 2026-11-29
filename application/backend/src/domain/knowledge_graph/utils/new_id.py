from uuid import uuid4


def new_id(prefix: str) -> str:
    """YAML で手書きする ID と衝突しない ID を採番する。"""
    return f"{prefix}-{uuid4().hex[:12]}"
