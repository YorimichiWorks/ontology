import re
from collections.abc import Callable, Collection, Sequence
from dataclasses import asdict
from typing import Any, LiteralString

from neo4j import Driver, ManagedTransaction, Query, Record, RoutingControl
from neo4j.exceptions import DriverError, Neo4jError
from neo4j.time import DateTime

from domain.knowledge_graph.entities.graph_snapshot import (
    GraphSnapshot,
    SnapshotNode,
    SnapshotRelationship,
)
from domain.knowledge_graph.entities.knowledge_summary import KnowledgeSummary
from domain.knowledge_graph.entities.node import Node
from domain.knowledge_graph.entities.note import Note
from domain.knowledge_graph.entities.relationship import Relationship
from domain.knowledge_graph.entities.source import Source
from domain.knowledge_graph.entities.tag_count import TagCount
from domain.knowledge_graph.errors import (
    GraphNotEmptyError,
    GraphUnavailableError,
    InvalidSnapshotError,
    KnowledgeNotFoundError,
    SourceReferencedError,
)
from domain.knowledge_graph.ports.knowledge_editor import KnowledgeLabel

_QUERY_TIMEOUT_SECONDS = 20

# 資料の原文(body)は検索対象にしない。
_LIST_SEARCH_DOCUMENTS = """
MATCH (n)
WHERE n.name IS :: STRING NOT NULL
RETURN elementId(n) AS key, n.name AS name,
       CASE
         WHEN n:Note THEN n.body
         WHEN n:Source THEN n.summary
       END AS text
"""

_FIND_BY_KEYS = """
UNWIND $keys AS key
MATCH (n)
WHERE elementId(n) = key
RETURN key, labels(n) AS labels, properties(n) AS properties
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

_LIST_TAGS = """
MATCH (t:Tag)
OPTIONAL MATCH (n:Note)-[:TAGGED]->(t)
WITH t, count(DISTINCT n) AS note_count
RETURN t.name AS name, note_count
ORDER BY note_count DESC, name
"""

# Neo4j の降順は null が先頭になるため、更新日時のないノードは明示的に末尾にする。
_LIST_NOTES = """
MATCH (n:Note)
WHERE ($kind IS NULL OR n.kind = $kind)
  AND ($tag IS NULL OR EXISTS { MATCH (n)-[:TAGGED]->(:Tag {name: $tag}) })
RETURN n.id AS id, n.name AS title, n.kind AS kind, n.updated_at AS updated_at
ORDER BY updated_at IS NULL, updated_at DESC, id
SKIP $offset
LIMIT $limit
"""

_LIST_SOURCES = """
MATCH (n:Source)
WHERE $kind IS NULL OR n.kind = $kind
RETURN n.id AS id, n.name AS title, n.kind AS kind, n.updated_at AS updated_at
ORDER BY updated_at IS NULL, updated_at DESC, id
SKIP $offset
LIMIT $limit
"""

_CONSTRAINTS = (
    "CREATE CONSTRAINT source_id IF NOT EXISTS FOR (n:Source) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT note_id IF NOT EXISTS FOR (n:Note) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT tag_name IF NOT EXISTS FOR (n:Tag) REQUIRE n.name IS UNIQUE",
)

_FIND_SOURCE_ID = """
MATCH (n:Source {name: $title})
RETURN n.id AS id
ORDER BY id
LIMIT 1
"""

_FIND_NOTE_ID = """
MATCH (n:Note {name: $title})
RETURN n.id AS id
ORDER BY id
LIMIT 1
"""

_FIND_EXISTING_SOURCE_IDS = """
MATCH (n:Source)
WHERE n.id IN $ids
RETURN n.id AS id
"""

_FIND_EXISTING_NOTE_IDS = """
MATCH (n:Note)
WHERE n.id IN $ids
RETURN n.id AS id
"""

# created_at と updated_at は、アプリではなく DB の時刻で記録する。
# 追加では既存のノードを上書きしないよう、MERGE ではなく CREATE を使う。
_CREATE_SOURCE = """
CREATE (s:Source)
SET s = $row, s.created_at = datetime(), s.updated_at = datetime()
"""

_CREATE_NOTE = """
CREATE (n:Note)
SET n = $row, n.created_at = datetime(), n.updated_at = datetime()
"""

_SAVE_SOURCES = """
UNWIND $rows AS row
MERGE (s:Source {id: row.id})
ON CREATE SET s.created_at = datetime()
WITH s, row, s.created_at AS created_at
SET s = row, s.created_at = created_at, s.updated_at = datetime()
"""

_SAVE_NOTES = """
UNWIND $rows AS row
MERGE (n:Note {id: row.id})
ON CREATE SET n.created_at = datetime()
WITH n, row, n.created_at AS created_at
SET n = row, n.created_at = created_at, n.updated_at = datetime()
"""

# 取り込むノートから出るリレーションは、YAML の内容で作り直す。
_DELETE_NOTE_RELATIONSHIPS = """
MATCH (n:Note)-[r:REFERENCES|TAGGED|RELATED_TO]->()
WHERE n.id IN $ids
DELETE r
"""

_DELETE_NOTE_LINKS = {
    "references": """
MATCH (:Note {id: $id})-[r:REFERENCES]->()
DELETE r
""",
    "tags": """
MATCH (:Note {id: $id})-[r:TAGGED]->()
DELETE r
""",
    "related_notes": """
MATCH (:Note {id: $id})-[r:RELATED_TO]->()
DELETE r
""",
}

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
ON CREATE SET t.created_at = datetime(), t.updated_at = datetime()
MERGE (n)-[:TAGGED]->(t)
"""

_SAVE_RELATED_NOTES = """
UNWIND $rows AS row
MATCH (n:Note {id: row.note_id}), (m:Note {id: row.related_id})
MERGE (n)-[:RELATED_TO]->(m)
"""


_UPDATE_NOTE = """
MATCH (n:Note {id: $id})
SET n += $changes, n.updated_at = datetime()
RETURN n.id AS id
"""

_UPDATE_SOURCE = """
MATCH (n:Source {id: $id})
SET n += $changes, n.updated_at = datetime()
RETURN n.id AS id
"""

_DELETE_NOTE = """
MATCH (n:Note {id: $id})
WITH n, n.id AS id
DETACH DELETE n
RETURN id
"""

# id への自己代入で、参照を調べる前に Source の書き込みロックを取る。
_DELETE_SOURCE = """
MATCH (s:Source {id: $id})
SET s.id = s.id
WITH s, $force OR NOT EXISTS { MATCH (:Note)-[:REFERENCES]->(s) } AS allowed
FOREACH (_ IN CASE WHEN allowed THEN [1] ELSE [] END | DETACH DELETE s)
RETURN allowed
"""


_SNAPSHOT_NODES = """
MATCH (n)
RETURN elementId(n) AS key, labels(n) AS labels, properties(n) AS properties
"""

_SNAPSHOT_RELATIONSHIPS = """
MATCH (a)-[r]->(b)
RETURN elementId(a) AS start_key, type(r) AS type, elementId(b) AS end_key,
       properties(r) AS properties
"""


class Neo4jGraphRepository:
    def __init__(self, driver: Driver, database: str) -> None:
        self._driver = driver
        self._database = database

    def list_search_documents(self) -> dict[str, tuple[str, str]]:
        """ノードごとの名前と、名前以外の検索対象の文章を返す。"""
        return {
            record["key"]: (record["name"], record["text"] or "")
            for record in self._read(_LIST_SEARCH_DOCUMENTS)
        }

    def find_by_keys(self, keys: Sequence[str]) -> list[Node]:
        if not keys:
            return []
        nodes = {
            record["key"]: _to_node(record) for record in self._read(_FIND_BY_KEYS, keys=list(keys))
        }
        return [nodes[key] for key in keys if key in nodes]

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

    def list_tags(self) -> list[TagCount]:
        return [TagCount(**record.data()) for record in self._read(_LIST_TAGS)]

    def list_notes(
        self, tag: str | None, kind: str | None, limit: int, offset: int
    ) -> list[KnowledgeSummary]:
        records = self._read(_LIST_NOTES, tag=tag, kind=kind, limit=limit, offset=offset)
        return [_to_summary(record) for record in records]

    def list_sources(self, kind: str | None, limit: int, offset: int) -> list[KnowledgeSummary]:
        records = self._read(_LIST_SOURCES, kind=kind, limit=limit, offset=offset)
        return [_to_summary(record) for record in records]

    def find_source_id(self, title: str) -> str | None:
        records = self._read(_FIND_SOURCE_ID, title=title)
        return records[0]["id"] if records else None

    def find_note_id(self, title: str) -> str | None:
        records = self._read(_FIND_NOTE_ID, title=title)
        return records[0]["id"] if records else None

    def find_existing_source_ids(self, ids: Collection[str]) -> set[str]:
        return {record["id"] for record in self._read(_FIND_EXISTING_SOURCE_IDS, ids=list(ids))}

    def find_existing_note_ids(self, ids: Collection[str]) -> set[str]:
        return {record["id"] for record in self._read(_FIND_EXISTING_NOTE_IDS, ids=list(ids))}

    def add_source(self, source: Source) -> None:
        self._write(_create_source, source)

    def add_note(self, note: Note) -> None:
        self._write(_create_note, note)

    def update(self, label: KnowledgeLabel, id: str, changes: dict[str, str | None]) -> None:
        query = _UPDATE_NOTE if label == "Note" else _UPDATE_SOURCE
        row = _with_name(dict(changes)) if "title" in changes else changes
        self._write(_change_node, query, label, id, {"changes": row})

    def update_note(
        self, id: str, changes: dict[str, str | None], links: dict[str, Sequence[Any]]
    ) -> None:
        row = _with_name(dict(changes)) if "title" in changes else changes
        self._write(_update_note, id, row, links)

    def delete_note(self, id: str) -> None:
        self._write(_change_node, _DELETE_NOTE, "Note", id, {})

    def delete_source(self, id: str, force: bool) -> None:
        self._write(_change_node, _DELETE_SOURCE, "Source", id, {"force": force})

    def save(self, sources: Sequence[Source], notes: Sequence[Note]) -> None:
        self._write(_save_all, sources, notes)

    def read_snapshot(self) -> GraphSnapshot:
        try:
            with self._driver.session(
                database=self._database,
                bookmark_manager=self._driver.execute_query_bookmark_manager,
            ) as session:
                return session.execute_read(_read_all)
        except (Neo4jError, DriverError) as e:
            raise GraphUnavailableError("Failed to read from Neo4j") from e

    def restore_snapshot(self, snapshot: GraphSnapshot, replace: bool) -> None:
        # ラベルと型はクエリに埋め込むため、書き込む前にすべて検査する。
        _check_names(snapshot.nodes, snapshot.relationships)
        self._write(_restore_all, snapshot, replace)

    def _write(self, work: Callable[..., None], *args: Any) -> None:
        """一意制約を用意してから、work を1つのトランザクションで実行する。"""
        try:
            for constraint in _CONSTRAINTS:
                self._driver.execute_query(constraint, database_=self._database)
            # 直後の読み取り(execute_query)に書き込みが反映されるようにする。
            with self._driver.session(
                database=self._database,
                bookmark_manager=self._driver.execute_query_bookmark_manager,
            ) as session:
                session.execute_write(work, *args)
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


def _read_all(tx: ManagedTransaction) -> GraphSnapshot:
    """読み取り中の書き込みで両端がそろわない場合は、GraphSnapshot の検査で失敗する。

    復元できないラベル名や型名がある場合も、書き出しの時点で失敗させる。
    """
    nodes = tuple(
        SnapshotNode(r["key"], tuple(sorted(r["labels"])), r["properties"])
        for r in tx.run(_SNAPSHOT_NODES)
    )
    relationships = tuple(
        SnapshotRelationship(r["start_key"], r["type"], r["end_key"], r["properties"])
        for r in tx.run(_SNAPSHOT_RELATIONSHIPS)
    )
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


def _to_node(record: Record) -> Node:
    return Node(
        key=record["key"],
        labels=tuple(record["labels"]),
        properties={
            # Neo4j の日時型は JSON にできないため、ISO 8601 の文字列にする。
            name: value.iso_format() if isinstance(value, DateTime) else value
            for name, value in record["properties"].items()
        },
    )


def _to_summary(record: Record) -> KnowledgeSummary:
    updated_at = record["updated_at"]
    return KnowledgeSummary(
        id=record["id"],
        title=record["title"],
        kind=record["kind"],
        updated_at=None if updated_at is None else updated_at.iso_format(),
    )


def _change_node(
    tx: ManagedTransaction,
    query: LiteralString,
    label: KnowledgeLabel,
    id: str,
    parameters: dict[str, Any],
) -> None:
    record = tx.run(query, id=id, **parameters).single()
    if record is None:
        raise KnowledgeNotFoundError(f"{label} が見つかりません (id={id})")
    if query == _DELETE_SOURCE and not record["allowed"]:
        raise SourceReferencedError(
            f"資料 (id={id}) はノートから参照されています。"
            "削除するには force=true を指定してください。"
        )


def _update_note(
    tx: ManagedTransaction, id: str, changes: dict[str, Any], links: dict[str, Sequence[Any]]
) -> None:
    """プロパティと、指定された種類のリレーションを1つのトランザクションで置き換える。"""
    _change_node(tx, _UPDATE_NOTE, "Note", id, {"changes": changes})
    for name, values in links.items():
        tx.run(_DELETE_NOTE_LINKS[name], id=id)
        if name == "references":
            rows = [{"note_id": id, **asdict(r)} for r in values]
            _save_links(tx, _SAVE_REFERENCES, rows, len(rows))
        elif name == "tags":
            tx.run(_SAVE_TAGS, rows=[{"note_id": id, "tag": t} for t in values])
        else:
            rows = [{"note_id": id, "related_id": r} for r in set(values)]
            _save_links(tx, _SAVE_RELATED_NOTES, rows, len(rows))


def _save_links(
    tx: ManagedTransaction, query: LiteralString, rows: list[dict[str, Any]], expected: int
) -> None:
    """置換先が削除済みで MATCH から外れた場合は、例外でロールバックする。

    リレーションの作成は両端のノードをロックするため、作成できた時点で
    置換先はコミットまで削除されない。
    """
    created = tx.run(query, rows=rows).consume().counters.relationships_created
    if created != expected:
        raise KnowledgeNotFoundError("置換先のノートまたは資料が見つかりません")


def _create_source(tx: ManagedTransaction, source: Source) -> None:
    tx.run(_CREATE_SOURCE, row=_source_row(source))


def _create_note(tx: ManagedTransaction, note: Note) -> None:
    tx.run(_CREATE_NOTE, row=_note_row(note))
    _save_note_relationships(tx, [note])


def _save_all(tx: ManagedTransaction, sources: Sequence[Source], notes: Sequence[Note]) -> None:
    """1つのトランザクションで保存する。"""
    tx.run(_SAVE_SOURCES, rows=[_source_row(source) for source in sources])
    tx.run(_SAVE_NOTES, rows=[_note_row(note) for note in notes])
    tx.run(_DELETE_NOTE_RELATIONSHIPS, ids=[note.id for note in notes])
    _save_note_relationships(tx, notes)


def _save_note_relationships(tx: ManagedTransaction, notes: Sequence[Note]) -> None:
    tx.run(
        _SAVE_REFERENCES,
        rows=[{"note_id": n.id, **asdict(r)} for n in notes for r in n.references],
    )
    tx.run(_SAVE_TAGS, rows=[{"note_id": n.id, "tag": t} for n in notes for t in n.tags])
    tx.run(
        _SAVE_RELATED_NOTES,
        rows=[{"note_id": n.id, "related_id": r} for n in notes for r in n.related_notes],
    )


def _source_row(source: Source) -> dict[str, Any]:
    return _with_name(asdict(source))


def _note_row(note: Note) -> dict[str, Any]:
    return _with_name({"id": note.id, "title": note.title, "kind": note.kind, "body": note.body})


def _with_name(row: dict[str, Any]) -> dict[str, Any]:
    """title はノードの name にする。"""
    row["name"] = row.pop("title")
    return row
