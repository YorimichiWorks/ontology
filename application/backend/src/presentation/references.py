from collections.abc import Sequence
from typing import Protocol

from domain.knowledge_graph.entities.note import Reference


class ReferenceFields(Protocol):
    """MCP と REST の参照の入力型が共通して持つ項目。"""

    source_id: str
    location: str | None


def to_references(items: Sequence[ReferenceFields] | None) -> list[Reference] | None:
    """入力の参照をドメインの値に変換する。未指定 (None) はそのまま返す。"""
    if items is None:
        return None
    return [Reference(item.source_id, item.location) for item in items]
