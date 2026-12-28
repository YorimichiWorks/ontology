import re
from collections.abc import Sequence
from typing import Any

from neo4j import ManagedTransaction

from domain.knowledge_graph.entities.graph_snapshot import (
    GraphSnapshot,
    SnapshotNode,
    SnapshotRelationship,
)
from domain.knowledge_graph.errors import GraphNotEmptyError, InvalidSnapshotError
from infrastructure.neo4j_store.neo4j_executor import Neo4jExecutor

_SNAPSHOT_NODES = """
MATCH (n)
RETURN elementId(n) AS key, labels(n) AS labels, properties(n) AS properties
"""

_SNAPSHOT_RELATIONSHIPS = """
MATCH (a)-[r]->(b)
RETURN elementId(a) AS start_key, type(r) AS type, elementId(b) AS end_key,
       properties(r) AS properties
"""


_CONSTRAINTS = """
SHOW CONSTRAINTS YIELD type, labelsOrTypes, properties
RETURN type, labelsOrTypes, properties
"""

# Neo4j の版によって、一意制約の種類名が異なる。
_UNIQUE_CONSTRAINT_TYPES = frozenset({"UNIQUENESS", "NODE_PROPERTY_UNIQUENESS", "NODE_KEY"})


class Neo4jSnapshotRepository:
    def __init__(self, executor: Neo4jExecutor) -> None:
        self._executor = executor

    def read_snapshot(self, *, check_names: bool = True) -> GraphSnapshot:
        return self._executor.read_transaction(lambda tx: _read_all(tx, check_names))

    def read_unique_constraints(self) -> frozenset[tuple[str, str]]:
        """1つのプロパティだけに掛かる一意制約を返す。"""
        return frozenset(
            (r["labelsOrTypes"][0], r["properties"][0])
            for r in self._executor.read(_CONSTRAINTS)
            if r["type"] in _UNIQUE_CONSTRAINT_TYPES
            and len(r["labelsOrTypes"]) == 1
            and len(r["properties"]) == 1
        )

    def restore_snapshot(self, snapshot: GraphSnapshot, replace: bool) -> None:
        # ラベルと型はクエリに埋め込むため、書き込む前にすべて検査する。
        _check_names(snapshot.nodes, snapshot.relationships)
        self._executor.write(_restore_all, snapshot, replace)


def _read_all(tx: ManagedTransaction, check_names: bool = True) -> GraphSnapshot:
    """読み取り中の書き込みで両端がそろわない場合は、GraphSnapshot の検査で失敗する。

    check_names が真なら、復元できないラベル名や型名も、書き出しの時点で失敗させる。
    """
    nodes = tuple(
        SnapshotNode(r["key"], tuple(sorted(r["labels"])), r["properties"])
        for r in tx.run(_SNAPSHOT_NODES)
    )
    relationships = tuple(
        SnapshotRelationship(r["start_key"], r["type"], r["end_key"], r["properties"])
        for r in tx.run(_SNAPSHOT_RELATIONSHIPS)
    )
    if check_names:
        _check_names(nodes, relationships)
    return GraphSnapshot(nodes, relationships)


def _check_names(
    nodes: Sequence[SnapshotNode], relationships: Sequence[SnapshotRelationship]
) -> None:
    """クエリに埋め込むラベル名と型名を、すべて検査する。"""
    for node in nodes:
        for label in node.labels:
            _quote(label)
    for relationship in relationships:
        _quote(relationship.type)


def _restore_all(tx: ManagedTransaction, snapshot: GraphSnapshot, replace: bool) -> None:
    """削除と書き込みを1つのトランザクションで行い、失敗時は元のデータを残す。"""
    if replace:
        tx.run("MATCH (n) DETACH DELETE n").consume()
    elif tx.run("MATCH (n) RETURN n LIMIT 1").peek() is not None:
        raise GraphNotEmptyError("Target graph is not empty")

    nodes_by_labels: dict[tuple[str, ...], list[dict[str, Any]]] = {}
    for node in snapshot.nodes:
        nodes_by_labels.setdefault(node.labels, []).append(
            {"key": node.key, "properties": node.properties}
        )
    new_ids: dict[str, str] = {}
    for labels, rows in nodes_by_labels.items():
        label_clause = "".join(f":{_quote(label)}" for label in labels)
        result = tx.run(
            f"UNWIND $rows AS row CREATE (n{label_clause}) SET n = row.properties "
            "RETURN row.key AS key, elementId(n) AS id",
            rows=rows,
        )
        new_ids.update({r["key"]: r["id"] for r in result})

    relationships_by_type: dict[str, list[dict[str, Any]]] = {}
    for r in snapshot.relationships:
        relationships_by_type.setdefault(r.type, []).append(
            {"start": new_ids[r.start_key], "end": new_ids[r.end_key], "properties": r.properties}
        )
    for relationship_type, rows in relationships_by_type.items():
        query = (
            "UNWIND $rows AS row "
            "MATCH (a) WHERE elementId(a) = row.start "
            "MATCH (b) WHERE elementId(b) = row.end "
            f"CREATE (a)-[r:{_quote(relationship_type)}]->(b) SET r = row.properties"
        )
        created = tx.run(query, rows=rows).consume().counters.relationships_created
        if created != len(rows):
            raise InvalidSnapshotError("Failed to restore all relationships")


def _quote(name: str) -> str:
    """ラベル名と型名。文字、数字、_ 以外はクエリに埋め込まない。"""
    if not re.fullmatch(r"\w+", name):
        raise InvalidSnapshotError("Unsupported label or relationship type name")
    return f"`{name}`"
