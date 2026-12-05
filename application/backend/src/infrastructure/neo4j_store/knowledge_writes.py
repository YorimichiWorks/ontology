"""追加・更新と投入で共有する、行への変換とリレーションの保存。"""

from collections.abc import Sequence
from dataclasses import asdict
from typing import Any

from neo4j import ManagedTransaction

from domain.knowledge_graph.entities.note import Note
from domain.knowledge_graph.entities.source import Source

SAVE_REFERENCES = """
UNWIND $rows AS row
MATCH (n:Note {id: row.note_id}), (s:Source {id: row.source_id})
CREATE (n)-[r:REFERENCES]->(s)
SET r.location = row.location
"""

SAVE_TAGS = """
UNWIND $rows AS row
MATCH (n:Note {id: row.note_id})
MERGE (t:Tag {name: row.tag})
ON CREATE SET t.created_at = datetime(), t.updated_at = datetime()
MERGE (n)-[:TAGGED]->(t)
"""

SAVE_RELATED_NOTES = """
UNWIND $rows AS row
MATCH (n:Note {id: row.note_id}), (m:Note {id: row.related_id})
MERGE (n)-[:RELATED_TO]->(m)
"""


def save_note_relationships(tx: ManagedTransaction, notes: Sequence[Note]) -> None:
    tx.run(
        SAVE_REFERENCES,
        rows=[{"note_id": n.id, **asdict(r)} for n in notes for r in n.references],
    )
    tx.run(SAVE_TAGS, rows=[{"note_id": n.id, "tag": t} for n in notes for t in n.tags])
    tx.run(
        SAVE_RELATED_NOTES,
        rows=[{"note_id": n.id, "related_id": r} for n in notes for r in n.related_notes],
    )


def source_row(source: Source) -> dict[str, Any]:
    return with_name(asdict(source))


def note_row(note: Note) -> dict[str, Any]:
    return with_name({"id": note.id, "title": note.title, "kind": note.kind, "body": note.body})


def with_name(row: dict[str, Any]) -> dict[str, Any]:
    """title はノードの name にする。"""
    row["name"] = row.pop("title")
    return row
