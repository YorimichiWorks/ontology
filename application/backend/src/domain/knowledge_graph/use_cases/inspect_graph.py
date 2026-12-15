from dataclasses import dataclass

from domain.knowledge_graph.entities.finding import Finding
from domain.knowledge_graph.ports.graph_snapshot_repository import (
    GraphSnapshotReader,
    UniqueConstraintReader,
)
from domain.knowledge_graph.utils.inspection_rules import INSPECTION_RULES
from domain.knowledge_graph.utils.structure_rules import find_missing_constraints


@dataclass(frozen=True)
class InspectionReport:
    note_count: int
    source_count: int
    tag_count: int
    findings: tuple[Finding, ...]


class InspectGraph:
    def __init__(
        self, reader: GraphSnapshotReader, constraint_reader: UniqueConstraintReader
    ) -> None:
        self._reader = reader
        self._constraint_reader = constraint_reader

    def execute(self) -> InspectionReport:
        """グラフ全体を1回読み、すべての検査ルールを適用する。書き込みはしない。"""
        snapshot = self._reader.read_snapshot(check_names=False)
        constraints = self._constraint_reader.read_unique_constraints()
        note_count, source_count, tag_count = (
            sum(label in node.labels for node in snapshot.nodes)
            for label in ("Note", "Source", "Tag")
        )
        findings = (
            *(finding for rule in INSPECTION_RULES for finding in rule(snapshot)),
            *find_missing_constraints(snapshot, constraints),
        )
        return InspectionReport(note_count, source_count, tag_count, findings)
