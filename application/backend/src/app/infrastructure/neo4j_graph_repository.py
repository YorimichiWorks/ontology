from collections.abc import Collection, Sequence
from dataclasses import asdict
from typing import Any, LiteralString

from neo4j import Driver, ManagedTransaction, Query, Record, RoutingControl
from neo4j.exceptions import DriverError, Neo4jError

from app.domain.knowledge_graph.entities.node import Node
from app.domain.knowledge_graph.entities.note import Note
from app.domain.knowledge_graph.entities.relationship import Relationship
from app.domain.knowledge_graph.entities.source import Source
from app.domain.knowledge_graph.errors import GraphUnavailableError

_QUERY_TIMEOUT_SECONDS = 20

_FIND_BY_NAME = """
MATCH (n)
WHERE toLower(n.name) CONTAINS toLower($name)
RETURN elementId(n) AS key, labels(n) AS labels, properties(n) AS properties
ORDER BY n.name, key
LIMIT $limit
"""

_FIND_NEIGHBORS = """
MATCH (s)--(n)
WHERE elementId(s) IN $keys AND NOT elementId(n) IN $excluded_keys
WITH DISTINCT n
RETURN elementId(n) AS key, labels(n) AS labels, properties(n) AS properties
ORDER BY n.name, key
LIMIT $limit
"""

_FIND_RELATIONSHIPS = """
MATCH (a)-[r]->(b)
WHERE elementId(a) IN $keys AND elementId(b) IN $keys
RETURN elementId(a) AS start_key, type(r) AS type, elementId(b) AS end_key,
       properties(r) AS properties
ORDER BY start_key, type, end_key
"""

_CONSTRAINTS = (
    "CREATE CONSTRAINT source_id IF NOT EXISTS FOR (n:Source) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT note_id IF NOT EXISTS FOR (n:Note) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT tag_name IF NOT EXISTS FOR (n:Tag) REQUIRE n.name IS UNIQUE",
)

_SAVE_SOURCES = """
UNWIND $rows AS row
MERGE (s:Source {id: row.id})
SET s = row
"""

_SAVE_NOTES = """
UNWIND $rows AS row
MERGE (n:Note {id: row.id})
SET n = row
"""

# 取り込むノートから出るリレーションは、YAML の内容で作り直す。
_DELETE_NOTE_RELATIONSHIPS = """
MATCH (n:Note)-[r:REFERENCES|TAGGED|RELATED_TO]->()
WHERE n.id IN $ids
DELETE r
"""

_SAVE_REFERENCES = """
UNWIND $rows AS row
MATCH (n:Note {id: row.note_id}), (s:Source {id: row.source_id})
CREATE (n)-[r:REFERENCES]->(s)
SET r.location = row.location
"""

_SAVE_TAGS = """
UNWIND $rows AS row
MATCH (n:Note {id: row.note_id})
MERGE (t:Tag {name: row.tag})
MERGE (n)-[:TAGGED]->(t)
"""

_SAVE_RELATED_NOTES = """
UNWIND $rows AS row
MATCH (n:Note {id: row.note_id}), (m:Note {id: row.related_id})
MERGE (n)-[:RELATED_TO]->(m)
"""


class Neo4jGraphRepository:
    def __init__(self, driver: Driver, database: str) -> None:
        self._driver = driver
        self._database = database

    def find_by_name(self, name: str, limit: int) -> list[Node]:
        records = self._read(_FIND_BY_NAME, name=name, limit=limit)
        return [_to_node(record) for record in records]

    def find_neighbors(
        self, keys: Collection[str], excluded_keys: Collection[str], limit: int
    ) -> list[Node]:
        records = self._read(
            _FIND_NEIGHBORS, keys=list(keys), excluded_keys=list(excluded_keys), limit=limit
        )
        return [_to_node(record) for record in records]

    def find_relationships(self, keys: Collection[str]) -> list[Relationship]:
        records = self._read(_FIND_RELATIONSHIPS, keys=list(keys))
        return [Relationship(**record.data()) for record in records]

    def save(self, sources: Sequence[Source], notes: Sequence[Note]) -> None:
        try:
            for constraint in _CONSTRAINTS:
                self._driver.execute_query(constraint, database_=self._database)
            with self._driver.session(database=self._database) as session:
                session.execute_write(_save_all, sources, notes)
        except (Neo4jError, DriverError) as e:
            raise GraphUnavailableError("Failed to write to Neo4j") from e

    def _read(self, query: LiteralString, **parameters: Any) -> list[Record]:
        try:
            result = self._driver.execute_query(
                Query(query, timeout=_QUERY_TIMEOUT_SECONDS),
                parameters,
                routing_=RoutingControl.READ,
                database_=self._database,
            )
        except (Neo4jError, DriverError) as e:
            raise GraphUnavailableError("Failed to read from Neo4j") from e
        return result.records


def _to_node(record: Record) -> Node:
    return Node(
        key=record["key"],
        labels=tuple(record["labels"]),
        properties=record["properties"],
    )


def _save_all(tx: ManagedTransaction, sources: Sequence[Source], notes: Sequence[Note]) -> None:
    """1つのトランザクションで保存する。YAML の title はノードの name にする。"""
    source_rows = [_with_name(asdict(source)) for source in sources]
    note_rows = [
        _with_name({"id": n.id, "title": n.title, "kind": n.kind, "body": n.body}) for n in notes
    ]
    tx.run(_SAVE_SOURCES, rows=source_rows)
    tx.run(_SAVE_NOTES, rows=note_rows)
    tx.run(_DELETE_NOTE_RELATIONSHIPS, ids=[note.id for note in notes])
    tx.run(
        _SAVE_REFERENCES,
        rows=[{"note_id": n.id, **asdict(r)} for n in notes for r in n.references],
    )
    tx.run(_SAVE_TAGS, rows=[{"note_id": n.id, "tag": t} for n in notes for t in n.tags])
    tx.run(
        _SAVE_RELATED_NOTES,
        rows=[{"note_id": n.id, "related_id": r} for n in notes for r in n.related_notes],
    )


def _with_name(row: dict[str, Any]) -> dict[str, Any]:
    row["name"] = row.pop("title")
    return row
