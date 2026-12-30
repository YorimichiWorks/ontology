from collections.abc import Callable, Collection, Sequence
from dataclasses import asdict
from typing import Any, LiteralString

from neo4j import ManagedTransaction

from domain.knowledge_graph.entities.note import Note, NoteLinkChanges
from domain.knowledge_graph.entities.note_detail import NoteDetail
from domain.knowledge_graph.entities.source import Source
from domain.knowledge_graph.entities.source_detail import SourceDetail
from domain.knowledge_graph.errors import (
    DuplicateKnowledgeError,
    InvalidKnowledgeError,
    KnowledgeNotFoundError,
    SourceReferencedError,
    TagReferencedError,
)
from domain.knowledge_graph.limits import MAX_REFERENCES, MAX_RELATED_NOTES, MAX_TAGS
from domain.knowledge_graph.ports.knowledge_editor import KnowledgeLabel
from domain.knowledge_graph.ports.note_targets import NoteTargetFinder
from infrastructure.neo4j_store.knowledge_writes import (
    SAVE_REFERENCES,
    SAVE_RELATED_NOTES,
    SAVE_TAGS,
    note_row,
    source_row,
    with_name,
)
from infrastructure.neo4j_store.neo4j_detail_repository import (
    GET_NOTE,
    GET_SOURCE,
    note_detail,
    source_detail,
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

_REMOVE_REFERENCES = """
MATCH (:Note {id: $id})-[r:REFERENCES]->(s:Source)
WHERE s.id IN $source_ids
DELETE r
"""

_REMOVE_TAGS = """
MATCH (:Note {id: $id})-[r:TAGGED]->(t:Tag)
WHERE t.name IN $names
DELETE r
"""

_REMOVE_RELATED_NOTES = """
MATCH (:Note {id: $id})-[r:RELATED_TO]->(m:Note)
WHERE m.id IN $related_ids
DELETE r
"""

# 同じ (source_id, location) の参照がすでにあれば作らない。location の未指定と空は同じとみなす。
# 参照先が見つかった行数を返し、削除済みの資料を検出する。
_ADD_REFERENCES = """
UNWIND $rows AS row
MATCH (n:Note {id: row.note_id}), (s:Source {id: row.source_id})
WITH n, s, row, EXISTS {
  MATCH (n)-[r:REFERENCES]->(s)
  WHERE coalesce(r.location, '') = coalesce(row.location, '')
} AS present
FOREACH (_ IN CASE WHEN present THEN [] ELSE [1] END |
  CREATE (n)-[r:REFERENCES]->(s)
  SET r.location = row.location
)
RETURN count(*) AS matched
"""

_ADD_RELATED_NOTES = """
UNWIND $rows AS row
MATCH (n:Note {id: row.note_id}), (m:Note {id: row.related_id})
MERGE (n)-[:RELATED_TO]->(m)
RETURN count(*) AS matched
"""

_COUNT_REFERENCES = """
MATCH (:Note {id: $id})-[r:REFERENCES]->()
RETURN count(r) AS total
"""

_COUNT_TAGS = """
MATCH (:Note {id: $id})-[r:TAGGED]->()
RETURN count(r) AS total
"""

_COUNT_RELATED_NOTES = """
MATCH (:Note {id: $id})-[r:RELATED_TO]->()
RETURN count(r) AS total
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

    def add_batch(self, sources: Sequence[Source], notes: Sequence[Note]) -> None:
        self._executor.write(_create_batch, sources, notes)

    def update_source(self, id: str, changes: dict[str, str | None]) -> SourceDetail:
        row = with_name(dict(changes)) if "title" in changes else changes
        return self._executor.write(_update_source, id, row)

    def update_note(
        self,
        id: str,
        changes: dict[str, str | None],
        links: NoteLinkChanges,
        validate: Callable[[NoteTargetFinder], None],
    ) -> NoteDetail:
        row = with_name(dict(changes)) if "title" in changes else changes
        return self._executor.write(_update_note, id, row, links, validate)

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


class _TransactionTargets:
    def __init__(self, tx: ManagedTransaction) -> None:
        self._tx = tx

    def find_existing_source_ids(self, ids: Collection[str]) -> set[str]:
        return {r["id"] for r in self._tx.run(_FIND_EXISTING_SOURCE_IDS, ids=list(ids))}

    def find_existing_note_ids(self, ids: Collection[str]) -> set[str]:
        return {r["id"] for r in self._tx.run(_FIND_EXISTING_NOTE_IDS, ids=list(ids))}


def _update_properties(
    tx: ManagedTransaction, label: KnowledgeLabel, id: str, changes: dict[str, Any]
) -> None:
    # リンクだけの更新でも updated_at の SET で対象をロックし、詳細取得まで保持する。
    query = _UPDATE_NOTE if label == "Note" else _UPDATE_SOURCE
    _change_node(tx, query, label, id, {"changes": changes})
    if "name" in changes:
        duplicate = tx.run(
            "MATCH (n:Note {name: $title}) WHERE n.id <> $id RETURN n.id AS id LIMIT 1"
            if label == "Note"
            else "MATCH (n:Source {name: $title}) WHERE n.id <> $id RETURN n.id AS id LIMIT 1",
            title=changes["name"],
            id=id,
        ).single()
        if duplicate is not None:
            raise DuplicateKnowledgeError(duplicate["id"])


def _update_source(tx: ManagedTransaction, id: str, changes: dict[str, Any]) -> SourceDetail:
    _update_properties(tx, "Source", id, changes)
    return source_detail(tx.run(GET_SOURCE, id=id).single(strict=True))


def _update_note(
    tx: ManagedTransaction,
    id: str,
    changes: dict[str, Any],
    links: NoteLinkChanges,
    validate: Callable[[NoteTargetFinder], None],
) -> NoteDetail:
    _update_properties(tx, "Note", id, changes)
    validate(_TransactionTargets(tx))
    _save_note_links(tx, id, links, replace=True)
    _apply_link_diff(tx, id, links)
    return note_detail(tx.run(GET_NOTE, id=id).single(strict=True))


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


def _apply_link_diff(tx: ManagedTransaction, id: str, links: NoteLinkChanges) -> None:
    """差分を適用し、反映後の件数が上限を超える場合は例外でロールバックする。"""
    if links.remove_reference_source_ids:
        tx.run(_REMOVE_REFERENCES, id=id, source_ids=list(links.remove_reference_source_ids))
    if links.remove_tags:
        tx.run(_REMOVE_TAGS, id=id, names=list(links.remove_tags))
    if links.remove_related_notes:
        tx.run(_REMOVE_RELATED_NOTES, id=id, related_ids=list(links.remove_related_notes))
    if links.add_references:
        rows = [{"note_id": id, **asdict(r)} for r in links.add_references]
        _check_matched(tx, _ADD_REFERENCES, rows)
        _check_total(tx, _COUNT_REFERENCES, id, "references", MAX_REFERENCES)
    if links.add_tags:
        tx.run(SAVE_TAGS, rows=[{"note_id": id, "tag": t} for t in links.add_tags])
        _check_total(tx, _COUNT_TAGS, id, "tags", MAX_TAGS)
    if links.add_related_notes:
        rows = [{"note_id": id, "related_id": r} for r in links.add_related_notes]
        _check_matched(tx, _ADD_RELATED_NOTES, rows)
        _check_total(tx, _COUNT_RELATED_NOTES, id, "related_notes", MAX_RELATED_NOTES)


def _check_matched(
    tx: ManagedTransaction, query: LiteralString, rows: list[dict[str, Any]]
) -> None:
    record = tx.run(query, rows=rows).single()
    if record is None or record["matched"] != len(rows):
        raise KnowledgeNotFoundError("参照先のノートまたは資料が見つかりません")


def _check_total(
    tx: ManagedTransaction, query: LiteralString, id: str, name: str, limit: int
) -> None:
    record = tx.run(query, id=id).single()
    if record is not None and record["total"] > limit:
        raise InvalidKnowledgeError(f"Note {name} exceeds the limit of {limit}")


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
    _create_note_links(tx, note)


def _create_batch(tx: ManagedTransaction, sources: Sequence[Source], notes: Sequence[Note]) -> None:
    """ノート同士の関連を張れるよう、全ノードを作ってからリレーションを作る。"""
    for source in sources:
        _create_source(tx, source)
    for note in notes:
        tx.run(_CREATE_NOTE, row=note_row(note))
    for note in notes:
        _create_note_links(tx, note)


def _create_note_links(tx: ManagedTransaction, note: Note) -> None:
    links = NoteLinkChanges(
        references=note.references, tags=note.tags, related_notes=note.related_notes
    )
    _save_note_links(tx, note.id, links, replace=False)
