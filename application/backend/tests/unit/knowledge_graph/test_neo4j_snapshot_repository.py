import pytest

from infrastructure.neo4j_store.neo4j_snapshot_repository import Neo4jSnapshotRepository


class _FakeExecutor:
    def __init__(self, records):
        self._records = records

    def read(self, query, **parameters):
        return self._records


def _constraint(type_, labels=("Note",), properties=("id",)):
    return {"type": type_, "labelsOrTypes": list(labels), "properties": list(properties)}


def _read_unique_constraints(*records):
    return Neo4jSnapshotRepository(_FakeExecutor(records)).read_unique_constraints()


@pytest.mark.parametrize("type_", ["UNIQUENESS", "NODE_PROPERTY_UNIQUENESS", "NODE_KEY"])
def test_reads_unique_constraint_of_each_type_name(type_):
    assert _read_unique_constraints(_constraint(type_)) == {("Note", "id")}


@pytest.mark.parametrize(
    "record",
    [
        _constraint("NODE_PROPERTY_EXISTENCE"),
        _constraint("RELATIONSHIP_PROPERTY_UNIQUENESS"),
        _constraint("NODE_PROPERTY_UNIQUENESS", properties=("id", "name")),
    ],
)
def test_ignores_constraints_that_do_not_make_a_property_unique(record):
    assert _read_unique_constraints(record) == set()
