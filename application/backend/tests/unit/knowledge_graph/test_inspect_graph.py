import json
from contextlib import nullcontext

from domain.knowledge_graph.entities.graph_snapshot import (
    GraphSnapshot,
    SnapshotNode,
    SnapshotRelationship,
)
from domain.knowledge_graph.errors import GraphUnavailableError
from domain.knowledge_graph.use_cases.inspect_graph import InspectGraph
from presentation.cli import inspect_graph as cli


class InMemoryGraph:
    def __init__(self, nodes=(), relationships=()):
        self.snapshot = GraphSnapshot(tuple(nodes), tuple(relationships))

    def read_snapshot(self):
        return self.snapshot


def note(id, title=None):
    return SnapshotNode(id, ("Note",), {"id": id, "name": title or id})


def source(id, title=None, summary="概要"):
    return SnapshotNode(id, ("Source",), {"id": id, "name": title or id, "summary": summary})


def tag(name):
    return SnapshotNode(f"tag:{name}", ("Tag",), {"name": name})


def link(start, type, end):
    return SnapshotRelationship(start, type, end, {})


def inspect(nodes=(), relationships=()):
    report = InspectGraph(InMemoryGraph(nodes, relationships)).execute()
    found = {}
    for finding in report.findings:
        found.setdefault(finding.rule, []).append(finding.targets)
    return found


def test_healthy_graph_has_no_findings():
    nodes = [note("n1"), source("s1"), tag("睡眠")]
    links = [link("n1", "REFERENCES", "s1"), link("n1", "TAGGED", "tag:睡眠")]

    assert inspect(nodes, links) == {}


def test_empty_graph_has_no_findings():
    assert inspect() == {}


def test_titles_are_compared_within_the_same_label():
    found = inspect([note("n2", "同じ"), note("n1", "同じ "), source("s1", "同じ")])

    assert found["duplicate-title"] == [("n1", "n2")]


def test_unused_tags_and_tag_variants():
    nodes = [note("n1"), tag("Python"), tag("ｐｙｔｈｏｎ"), tag("-"), tag("_")]
    found = inspect(nodes, [link("n1", "TAGGED", "tag:Python")])

    assert found["unused-tag"] == [("-",), ("_",), ("ｐｙｔｈｏｎ",)]
    assert found["tag-variant"] == [("Python", "ｐｙｔｈｏｎ")]


def test_note_related_from_either_side_is_not_isolated():
    found = inspect([note("n1"), note("n2"), note("n3")], [link("n1", "RELATED_TO", "n2")])

    assert found["isolated-note"] == [("n3",)]
    assert found["note-without-reference"] == [("n1",), ("n2",), ("n3",)]


def test_missing_and_blank_summaries():
    found = inspect([source("s1", summary=None), source("s2", summary=" "), source("s3")])

    assert found["source-without-summary"] == [("s1",), ("s2",)]


def run_cli(monkeypatch, graph, argv):
    monkeypatch.setattr(cli, "get_settings", lambda: None)
    monkeypatch.setattr(cli, "build_neo4j_driver", lambda settings: nullcontext())
    monkeypatch.setattr(cli, "build_inspect_graph", lambda driver, settings: InspectGraph(graph))
    return cli.main(argv)


def test_cli_prints_findings_and_succeeds(monkeypatch, capsys):
    assert run_cli(monkeypatch, InMemoryGraph([tag("読書")]), []) == 0

    output = capsys.readouterr().out
    assert "[warning] unused-tag (1件)" in output
    assert "合計: warning 1、info 0" in output


def test_cli_prints_json(monkeypatch, capsys):
    assert run_cli(monkeypatch, InMemoryGraph([tag("読書")]), ["--json"]) == 0

    report = json.loads(capsys.readouterr().out)
    assert report["tag_count"] == 1
    assert report["findings"][0]["targets"] == ["読書"]


def test_cli_fails_when_graph_is_unavailable(monkeypatch, capsys):
    class UnavailableGraph:
        def read_snapshot(self):
            raise GraphUnavailableError("Failed to read from Neo4j")

    assert run_cli(monkeypatch, UnavailableGraph(), []) == 1
    assert "error: Failed to read from Neo4j" in capsys.readouterr().err
