from neo4j import Record

from domain.knowledge_graph.entities.linked_knowledge import LinkedKnowledge
from domain.knowledge_graph.entities.note_detail import NoteDetail, ReferenceDetail
from domain.knowledge_graph.entities.source_detail import SourceDetail
from infrastructure.neo4j_store.neo4j_executor import Neo4jExecutor

# 関連ノートは、更新で置き換える向き(このノートから出るもの)だけを返す。
GET_NOTE = """
MATCH (n:Note {id: $id})
RETURN n.id AS id, n.name AS title, n.kind AS kind, n.body AS body, n.updated_at AS updated_at,
  [(n)-[r:REFERENCES]->(s:Source) | {source_id: s.id, title: s.name, location: r.location}]
    AS references,
  [(n)-[:TAGGED]->(t:Tag) | t.name] AS tags,
  [(n)-[:RELATED_TO]->(m:Note) | {id: m.id, title: m.name}] AS related_notes
"""

# 以前に登録した資料の原文(body)は、長いため返さない。
GET_SOURCE = """
MATCH (s:Source {id: $id})
RETURN s.id AS id, s.name AS title, s.kind AS kind, s.url AS url, s.summary AS summary,
  s.updated_at AS updated_at,
  [(m:Note)-[:REFERENCES]->(s) | {id: m.id, title: m.name}] AS referenced_by
"""


class Neo4jDetailRepository:
    def __init__(self, executor: Neo4jExecutor) -> None:
        self._executor = executor

    def get_note(self, id: str) -> NoteDetail | None:
        records = self._executor.read(GET_NOTE, id=id)
        if not records:
            return None
        return note_detail(records[0])

    def get_source(self, id: str) -> SourceDetail | None:
        records = self._executor.read(GET_SOURCE, id=id)
        if not records:
            return None
        return source_detail(records[0])


def _iso(record: Record) -> str | None:
    updated_at = record["updated_at"]
    return None if updated_at is None else updated_at.iso_format()


def _linked(rows: list[dict[str, str]]) -> tuple[LinkedKnowledge, ...]:
    return tuple(LinkedKnowledge(row["id"], row["title"]) for row in sorted(rows, key=_by_id))


def _by_id(row: dict[str, str]) -> str:
    return row["id"]


def note_detail(record: Record) -> NoteDetail:
    return NoteDetail(
        id=record["id"],
        title=record["title"],
        kind=record["kind"],
        body=record["body"] or "",
        updated_at=_iso(record),
        references=tuple(
            ReferenceDetail(r["source_id"], r["title"], r["location"])
            for r in sorted(record["references"], key=lambda r: r["source_id"])
        ),
        tags=tuple(sorted(record["tags"])),
        related_notes=_linked(record["related_notes"]),
    )


def source_detail(record: Record) -> SourceDetail:
    return SourceDetail(
        id=record["id"],
        title=record["title"],
        kind=record["kind"],
        url=record["url"],
        summary=record["summary"],
        updated_at=_iso(record),
        referenced_by=_linked(record["referenced_by"]),
    )
