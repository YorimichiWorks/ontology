from collections.abc import Sequence

from neo4j import ManagedTransaction

from domain.knowledge_graph.entities.note import Note
from domain.knowledge_graph.entities.source import Source
from infrastructure.neo4j_store.knowledge_writes import (
    note_row,
    save_note_relationships,
    source_row,
)
from infrastructure.neo4j_store.neo4j_executor import Neo4jExecutor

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


class Neo4jImportRepository:
    def __init__(self, executor: Neo4jExecutor) -> None:
        self._executor = executor

    def save(self, sources: Sequence[Source], notes: Sequence[Note]) -> None:
        self._executor.write(_save_all, sources, notes)


def _save_all(tx: ManagedTransaction, sources: Sequence[Source], notes: Sequence[Note]) -> None:
    """1つのトランザクションで保存する。"""
    tx.run(_SAVE_SOURCES, rows=[source_row(source) for source in sources])
    tx.run(_SAVE_NOTES, rows=[note_row(note) for note in notes])
    tx.run(_DELETE_NOTE_RELATIONSHIPS, ids=[note.id for note in notes])
    save_note_relationships(tx, notes)
