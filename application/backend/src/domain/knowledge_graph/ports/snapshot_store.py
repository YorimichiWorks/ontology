from typing import Protocol

from domain.knowledge_graph.entities.graph_snapshot import GraphSnapshot


class SnapshotStore(Protocol):
    def save(self, snapshot: GraphSnapshot) -> None: ...

    def load(self) -> GraphSnapshot:
        """壊れている場合は InvalidSnapshotError。"""
        ...
