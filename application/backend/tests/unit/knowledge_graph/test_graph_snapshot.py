import gzip

import pytest
from neo4j.time import Date, DateTime

from domain.knowledge_graph.entities.graph_snapshot import (
    GraphSnapshot,
    SnapshotNode,
    SnapshotRelationship,
)
from domain.knowledge_graph.errors import InvalidSnapshotError
from domain.knowledge_graph.use_cases.export_graph import ExportGraph
from domain.knowledge_graph.use_cases.restore_graph import RestoreGraph
from infrastructure.file_snapshot_store import FileSnapshotStore

SNAPSHOT = GraphSnapshot(
    nodes=(
        SnapshotNode(
            "a",
            ("Note",),
            {
                "body": "一行目\n二行目 三行目",
                "created_at": DateTime.from_iso_format("2026-01-02T03:04:05.123456789+00:00"),
                "dates": [Date(2026, 1, 2)],
            },
        ),
        SnapshotNode("b", ("Tag",), {"name": "タグ"}),
    ),
    relationships=(SnapshotRelationship("a", "TAGGED", "b", {}),),
)


class InMemoryGraph:
    def __init__(self, snapshot):
        self.snapshot = snapshot
        self.replace = None

    def read_snapshot(self):
        return self.snapshot

    def restore_snapshot(self, snapshot, replace):
        self.snapshot = snapshot
        self.replace = replace


def test_export_and_restore_keep_content(tmp_path):
    store = FileSnapshotStore(tmp_path / "graph.jsonl.gz")
    target = InMemoryGraph(None)

    assert ExportGraph(InMemoryGraph(SNAPSHOT), store).execute() == (2, 1)
    assert RestoreGraph(store, target).execute() == (2, 1)

    assert target.snapshot == SNAPSHOT
    assert target.replace is False


def test_empty_graph_is_not_exported_by_default(tmp_path):
    path = tmp_path / "graph.jsonl.gz"
    use_case = ExportGraph(InMemoryGraph(GraphSnapshot((), ())), FileSnapshotStore(path))

    with pytest.raises(InvalidSnapshotError):
        use_case.execute()
    assert not path.exists()
    assert use_case.execute(allow_empty=True) == (0, 0)


def test_unsupported_type_leaves_no_file(tmp_path):
    snapshot = GraphSnapshot((SnapshotNode("a", (), {"x": object()}),), ())

    with pytest.raises(InvalidSnapshotError):
        FileSnapshotStore(tmp_path / "graph.jsonl.gz").save(snapshot)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "damage",
    [
        lambda data: data[:-10],
        lambda data: b"not gzip",
        lambda data: gzip.compress(gzip.decompress(data).replace(b"TAGGED", b"OTHERS")),
    ],
)
def test_damaged_file_is_not_restored(tmp_path, damage):
    path = tmp_path / "graph.jsonl.gz"
    FileSnapshotStore(path).save(SNAPSHOT)
    path.write_bytes(damage(path.read_bytes()))
    target = InMemoryGraph(None)

    with pytest.raises(InvalidSnapshotError):
        RestoreGraph(FileSnapshotStore(path), target).execute()
    assert target.snapshot is None


def test_relationship_must_refer_to_existing_nodes():
    with pytest.raises(InvalidSnapshotError):
        GraphSnapshot((), (SnapshotRelationship("a", "TAGGED", "b", {}),))
