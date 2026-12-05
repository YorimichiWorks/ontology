from domain.knowledge_graph.errors import InvalidSnapshotError
from domain.knowledge_graph.ports.graph_snapshot_repository import GraphSnapshotReader
from domain.knowledge_graph.ports.snapshot_store import SnapshotStore


class ExportGraph:
    def __init__(self, reader: GraphSnapshotReader, store: SnapshotStore) -> None:
        self._reader = reader
        self._store = store

    def execute(self, allow_empty: bool = False) -> tuple[int, int]:
        """グラフを保存し、ノードとリレーションの件数を返す。"""
        snapshot = self._reader.read_snapshot()
        # データが消えた状態を、正常なバックアップとして残さない。
        if not snapshot.nodes and not allow_empty:
            raise InvalidSnapshotError("Graph is empty; nothing was exported")
        self._store.save(snapshot)
        return len(snapshot.nodes), len(snapshot.relationships)
