import pytest

from core.config import Settings
from core.container import build_neo4j_driver
from domain.knowledge_graph.errors import InvalidSnapshotError
from infrastructure.neo4j_store.neo4j_snapshot_repository import _read_all


class FakeTransaction:
    def __init__(self, label, relationship_type):
        self._results = iter(
            [
                [{"key": "a", "labels": [label], "properties": {}}],
                [{"start_key": "a", "type": relationship_type, "end_key": "a", "properties": {}}],
            ]
        )

    def run(self, query):
        return next(self._results)


@pytest.mark.parametrize(
    ("label", "relationship_type"), [("My Label", "TAGGED"), ("Note", "RELATED-TO")]
)
def test_unrestorable_names_fail_on_read(label, relationship_type):
    with pytest.raises(InvalidSnapshotError):
        _read_all(FakeTransaction(label, relationship_type))


@pytest.mark.parametrize("uri", ["htp://secret-host.example", "secret-host.example"])
def test_invalid_uri_is_not_shown(uri):
    settings = Settings(_env_file=None, neo4j_uri=uri, neo4j_password="dummy")

    with pytest.raises(ValueError) as error:
        build_neo4j_driver(settings)
    assert "secret-host" not in str(error.value)
    assert error.value.__suppress_context__


def test_unrestorable_names_can_be_read_for_inspection():
    snapshot = _read_all(FakeTransaction("My Label", "RELATED-TO"), check_names=False)

    assert snapshot.nodes[0].labels == ("My Label",)
