from collections.abc import Collection
from dataclasses import asdict
from typing import Any, LiteralString

from neo4j import ManagedTransaction

from domain.knowledge_graph.entities.note import Note, NoteLinkChanges
from domain.knowledge_graph.entities.source import Source
from domain.knowledge_graph.errors import (
    KnowledgeNotFoundError,
    SourceReferencedError,
    TagReferencedError,
)
from domain.knowledge_graph.ports.knowledge_editor import KnowledgeLabel
from infrastructure.neo4j_store.knowledge_writes import (
    SAVE_REFERENCES,
    SAVE_RELATED_NOTES,
    SAVE_TAGS,
    note_row,
    source_row,
    with_name,
)
from infrastructure.neo4j_store.neo4j_executor import Neo4jExecutor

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

_DELETE_NOTE_REFERENCES = """
MATCH (:Note {id: $id})-[r:REFERENCES]->()
DELETE r
"""

_DELETE_NOTE_TAGS = """
MATCH (:Note {id: $id})-[r:TAGGED]->()
DELETE r
"""

_DELETE_NOTE_RELATED_NOTES = """
MATCH (:Note {id: $id})-[r:RELATED_TO]->()
DELETE r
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

# _DELETE_SOURCE と同じく、使用状況を調べる前に Tag の書き込みロックを取る。
_DELETE_TAG = """
MATCH (t:Tag {name: $name})
SET t.name = t.name
WITH t, $force OR NOT EXISTS { MATCH (:Note)-[:TAGGED]->(t) } AS allowed
FOREACH (_ IN CASE WHEN allowed THEN [1] ELSE [] END | DETACH DELETE t)
RETURN allowed
"""


class Neo4jEditRepository:
    def __init__(self, executor: Neo4jExecutor) -> None:
        self._executor = executor

    def find_source_id(self, title: str) -> str | None:
        records = self._executor.read(_FIND_SOURCE_ID, title=title)
        return records[0]["id"] if records else None

    def find_note_id(self, title: str) -> str | None:
        records = self._executor.read(_FIND_NOTE_ID, title=title)
        return records[0]["id"] if records else None

    def find_existing_source_ids(self, ids: Collection[str]) -> set[str]:
        return {
            record["id"] for record in self._executor.read(_FIND_EXISTING_SOURCE_IDS, ids=list(ids))
        }

    def find_existing_note_ids(self, ids: Collection[str]) -> set[str]:
        return {
            record["id"] for record in self._executor.read(_FIND_EXISTING_NOTE_IDS, ids=list(ids))
        }

    def add_source(self, source: Source) -> None:
        self._executor.write(_create_source, source)

    def add_note(self, note: Note) -> None:
        self._executor.write(_create_note, note)

    def update(self, label: KnowledgeLabel, id: str, changes: dict[str, str | None]) -> None:
        query = _UPDATE_NOTE if label == "Note" else _UPDATE_SOURCE
        row = with_name(dict(changes)) if "title" in changes else changes
        self._executor.write(_change_node, query, label, id, {"changes": row})

    def update_note(self, id: str, changes: dict[str, str | None], links: NoteLinkChanges) -> None:
        row = with_name(dict(changes)) if "title" in changes else changes
        self._executor.write(_update_note, id, row, links)

    def delete_note(self, id: str) -> None:
        self._executor.write(_change_node, _DELETE_NOTE, "Note", id, {})

    def delete_source(self, id: str, force: bool) -> None:
        self._executor.write(_change_node, _DELETE_SOURCE, "Source", id, {"force": force})

    def delete_tag(self, name: str, force: bool) -> None:
        self._executor.write(_delete_tag, name, force)


def _delete_tag(tx: ManagedTransaction, name: str, force: bool) -> None:
    record = tx.run(_DELETE_TAG, name=name, force=force).single()
    if record is None:
        raise KnowledgeNotFoundError(f"Tag が見つかりません (name={name})")
    if not record["allowed"]:
        raise TagReferencedError(
            f"タグ (name={name}) はノートに付いています。"
            "削除するには force=true を指定してください。"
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
    tx: ManagedTransaction, id: str, changes: dict[str, Any], links: NoteLinkChanges
) -> None:
    """プロパティと、指定された種類のリレーションを1つのトランザクションで置き換える。"""
    _change_node(tx, _UPDATE_NOTE, "Note", id, {"changes": changes})
    _save_note_links(tx, id, links, replace=True)


def _save_note_links(
    tx: ManagedTransaction, id: str, links: NoteLinkChanges, *, replace: bool
) -> None:
    if links.references is not None:
        if replace:
            tx.run(_DELETE_NOTE_REFERENCES, id=id)
        rows = [{"note_id": id, **asdict(r)} for r in links.references]
        _save_links(tx, SAVE_REFERENCES, rows)
    if links.tags is not None:
        if replace:
            tx.run(_DELETE_NOTE_TAGS, id=id)
        tx.run(SAVE_TAGS, rows=[{"note_id": id, "tag": t} for t in links.tags])
    if links.related_notes is not None:
        if replace:
            tx.run(_DELETE_NOTE_RELATED_NOTES, id=id)
        rows = [{"note_id": id, "related_id": r} for r in set(links.related_notes)]
        _save_links(tx, SAVE_RELATED_NOTES, rows)


def _save_links(tx: ManagedTransaction, query: LiteralString, rows: list[dict[str, Any]]) -> None:
    """参照先が削除済みで MATCH から外れた場合は、例外でロールバックする。

    リレーションの作成は両端のノードをロックするため、作成できた時点で
    参照先はコミットまで削除されない。
    """
    created = tx.run(query, rows=rows).consume().counters.relationships_created
    if created != len(rows):
        raise KnowledgeNotFoundError("参照先のノートまたは資料が見つかりません")


def _create_source(tx: ManagedTransaction, source: Source) -> None:
    tx.run(_CREATE_SOURCE, row=source_row(source))


def _create_note(tx: ManagedTransaction, note: Note) -> None:
    tx.run(_CREATE_NOTE, row=note_row(note))
    links = NoteLinkChanges(
        references=note.references, tags=note.tags, related_notes=note.related_notes
    )
    _save_note_links(tx, note.id, links, replace=False)
