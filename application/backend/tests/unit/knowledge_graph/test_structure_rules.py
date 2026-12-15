from dataclasses import replace

import pytest
from inspection_fakes import inspect, link, note, source, tag

from domain.knowledge_graph import limits
from domain.knowledge_graph.entities.graph_snapshot import SnapshotNode


@pytest.mark.parametrize("value", [None, "", "  ", 1])
def test_required_properties_must_be_non_blank_strings(value):
    found = inspect([note("n1", kind=value), note("n2", body=value), source("s1", name=value)])

    assert found["missing-property"] == [("s1",), ("n1",), ("n2",)]


def test_tag_without_name_is_reported_with_element_key():
    blank = SnapshotNode("4:db:7", ("Tag",), {"name": " ", "created_at": 1, "updated_at": 1})

    assert inspect([blank])["missing-property"] == [("(要素ID: 4:db:7)",)]


def test_source_optional_properties_may_be_absent():
    s = source("s1", summary=None)
    del s.properties["summary"]

    assert "missing-property" not in inspect([s])


def test_missing_timestamps():
    found = inspect([note("n1", created_at=None), source("s1", updated_at=None), tag("読書")])

    assert found["missing-timestamp"] == [("s1",), ("n1",)]


def test_duplicate_ids_and_tag_names_without_constraints():
    nodes = [note("n1"), replace(note("n1"), key="other"), replace(source("n1"), key="s-n1")]
    nodes += [
        SnapshotNode("t1", ("Tag",), {"name": "a"}),
        SnapshotNode("t2", ("Tag",), {"name": "a"}),
    ]
    found = inspect(nodes)

    assert found["duplicate-id"] == [("n1",), ("a",)]


def test_self_loop_of_any_type():
    found = inspect([note("n1")], [link("n1", "RELATED_TO", "n1")])

    assert found["self-loop"] == [("n1",)]


def test_unexpected_labels():
    odd = SnapshotNode("k1", ("Note", "Draft"), {"id": "n9"})
    unlabeled = SnapshotNode("k2", (), {})
    other = SnapshotNode("k3", ("Person",), {"name": "p"})

    found = inspect([odd, unlabeled, other, note("n1")])

    assert found["unexpected-label"] == [("n9",), ("(要素ID: k2)",), ("(要素ID: k3)",)]


def test_unrestorable_label_names_are_reported_instead_of_failing():
    found = inspect([SnapshotNode("k1", ("my label",), {})])

    assert found["unexpected-label"] == [("(要素ID: k1)",)]


def test_invalid_relationships():
    nodes = [note("n1"), note("n2"), source("s1"), tag("a")]
    links = [
        link("n1", "REFERENCES", "s1"),
        link("n1", "TAGGED", "tag:a"),
        link("n1", "RELATED_TO", "n2"),
        link("s1", "REFERENCES", "n1"),
        link("n1", "TAGGED", "n2"),
        link("n1", "LIKES", "n2"),
    ]

    assert inspect(nodes, links)["invalid-relationship"] == [
        ("s1", "n1"),
        ("n1", "n2"),
        ("n1", "n2"),
    ]


def test_valid_relationships_are_not_reported():
    nodes = [note("n1"), note("n2"), source("s1"), tag("a")]
    links = [
        link("n1", "REFERENCES", "s1", location="p.1"),
        link("n1", "TAGGED", "tag:a"),
        link("n1", "RELATED_TO", "n2"),
    ]

    assert "invalid-relationship" not in inspect(nodes, links)


def test_text_limits_are_inclusive():
    nodes = [
        note("n1", body="a" * limits.MAX_NOTE_BODY_LENGTH),
        note("n2", body="a" * (limits.MAX_NOTE_BODY_LENGTH + 1)),
        source("s1", url="u" * (limits.MAX_URL_LENGTH + 1)),
        tag("t" * (limits.MAX_TAG_LENGTH + 1)),
    ]

    assert inspect(nodes)["limit-exceeded"] == [("n2",), ("s1",), ("t" * 51,)]


def test_relationship_count_and_location_limits():
    notes = [note("n1")] + [note(f"m{i}") for i in range(limits.MAX_RELATED_NOTES + 1)]
    sources = [source(f"s{i}") for i in range(limits.MAX_REFERENCES)]
    links = [link("n1", "RELATED_TO", m.key) for m in notes[1:]]
    links += [link("n1", "REFERENCES", s.key) for s in sources]
    links[-1] = link("n1", "REFERENCES", sources[-1].key, location="x" * 201)

    found = inspect(notes + sources, links)

    assert found["limit-exceeded"] == [("n1",)]


def test_unreferenced_sources():
    found = inspect([source("s1"), source("s2"), note("n1")], [link("n1", "REFERENCES", "s2")])

    assert found["unreferenced-source"] == [("s1",)]


def test_missing_constraints():
    found = inspect([note("n1")], constraints=frozenset({("Note", "id")}))

    assert found["missing-constraint"] == [("Source.id",), ("Tag.name",)]


def test_empty_graph_does_not_require_constraints():
    assert inspect(constraints=frozenset()) == {}
