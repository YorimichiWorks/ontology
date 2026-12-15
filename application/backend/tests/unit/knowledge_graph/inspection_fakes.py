"""検査のテストで使う、スナップショットの部品とインメモリのグラフ。"""

from domain.knowledge_graph.entities.graph_snapshot import (
    GraphSnapshot,
    SnapshotNode,
    SnapshotRelationship,
)
from domain.knowledge_graph.use_cases.inspect_graph import InspectGraph

ALL_CONSTRAINTS = frozenset({("Source", "id"), ("Note", "id"), ("Tag", "name")})
_TIMESTAMPS = {"created_at": "2026-01-01", "updated_at": "2026-01-01"}


class InMemoryGraph:
    def __init__(self, nodes=(), relationships=(), constraints=ALL_CONSTRAINTS):
        self.snapshot = GraphSnapshot(tuple(nodes), tuple(relationships))
        self.constraints = constraints
        self.check_names = None

    def read_snapshot(self, *, check_names=True):
        self.check_names = check_names
        return self.snapshot

    def read_unique_constraints(self):
        return self.constraints


def note(id, title=None, **properties):
    base = {"id": id, "name": title or id, "kind": "メモ", "body": "本文", **_TIMESTAMPS}
    return SnapshotNode(id, ("Note",), {**base, **properties})


def source(id, title=None, summary="概要", **properties):
    base = {"id": id, "name": title or id, "kind": "本", "summary": summary, **_TIMESTAMPS}
    return SnapshotNode(id, ("Source",), {**base, **properties})


def tag(name, **properties):
    return SnapshotNode(f"tag:{name}", ("Tag",), {"name": name, **_TIMESTAMPS, **properties})


def link(start, type, end, **properties):
    return SnapshotRelationship(start, type, end, properties)


def inspect(nodes=(), relationships=(), constraints=ALL_CONSTRAINTS):
    graph = InMemoryGraph(nodes, relationships, constraints)
    report = InspectGraph(graph, graph).execute()
    found = {}
    for finding in report.findings:
        found.setdefault(finding.rule, []).append(finding.targets)
    return found
