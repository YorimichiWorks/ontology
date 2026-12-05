from dataclasses import dataclass


@dataclass(frozen=True)
class KnowledgeSummary:
    """一覧に載せるノートまたは資料。本文は持たない。"""

    id: str
    title: str
    kind: str
    updated_at: str | None
