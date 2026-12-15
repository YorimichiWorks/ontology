from typing import Protocol

from domain.knowledge_graph.entities.graph_snapshot import GraphSnapshot


class GraphSnapshotReader(Protocol):
    def read_snapshot(self, *, check_names: bool = True) -> GraphSnapshot:
        """グラフ全体を読み取る。

        check_names が真なら、復元できないラベル名や型名で InvalidSnapshotError にする。
        検査のように、そうした不備を報告したい場合は偽にする。
        """
        ...


class UniqueConstraintReader(Protocol):
    def read_unique_constraints(self) -> frozenset[tuple[str, str]]:
        """一意制約を持つ (ラベル, プロパティ) の集合を返す。"""
        ...


class GraphSnapshotRestorer(Protocol):
    def restore_snapshot(self, snapshot: GraphSnapshot, replace: bool) -> None:
        """スナップショットを1つのトランザクションで書き込む。

        データがある場合、replace が偽なら GraphNotEmptyError、
        真なら全件を削除してから書き込む。
        """
        ...
