from domain.knowledge_graph.ports.graph_snapshot_repository import GraphSnapshotRestorer
from domain.knowledge_graph.ports.snapshot_store import SnapshotStore


class RestoreGraph:
    def __init__(self, store: SnapshotStore, restorer: GraphSnapshotRestorer) -> None:
        self._store = store
        self._restorer = restorer

    def execute(self, replace: bool = False) -> tuple[int, int]:
        """保存内容を検証してから復元し、ノードとリレーションの件数を返す。"""
        snapshot = self._store.load()
        self._restorer.restore_snapshot(snapshot, replace)
        return len(snapshot.nodes), len(snapshot.relationships)
