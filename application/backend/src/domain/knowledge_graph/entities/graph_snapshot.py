from dataclasses import dataclass
from typing import Any

from domain.knowledge_graph.errors import InvalidSnapshotError


@dataclass(frozen=True)
class SnapshotNode:
    key: str  # スナップショット内でリレーションの両端を指すためのキー
    labels: tuple[str, ...]
    properties: dict[str, Any]


@dataclass(frozen=True)
class SnapshotRelationship:
    start_key: str
    type: str
    end_key: str
    properties: dict[str, Any]


@dataclass(frozen=True)
class GraphSnapshot:
    """ある時点のグラフ全体。リレーションの両端は必ず nodes に含まれる。"""

    nodes: tuple[SnapshotNode, ...]
    relationships: tuple[SnapshotRelationship, ...]

    def __post_init__(self) -> None:
        keys = {node.key for node in self.nodes}
        if len(keys) != len(self.nodes):
            raise InvalidSnapshotError("Duplicate node key in snapshot")
        for r in self.relationships:
            if r.start_key not in keys or r.end_key not in keys:
                raise InvalidSnapshotError("Relationship refers to a missing node")
