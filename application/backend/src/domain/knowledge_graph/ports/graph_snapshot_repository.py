from typing import Protocol

from domain.knowledge_graph.entities.graph_snapshot import GraphSnapshot


class GraphSnapshotReader(Protocol):
    def read_snapshot(self) -> GraphSnapshot:
        """グラフ全体を読み取る。"""
        ...


class GraphSnapshotRestorer(Protocol):
    def restore_snapshot(self, snapshot: GraphSnapshot, replace: bool) -> None:
        """スナップショットを1つのトランザクションで書き込む。

        データがある場合、replace が偽なら GraphNotEmptyError、
        真なら全件を削除してから書き込む。
        """
        ...
