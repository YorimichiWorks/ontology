from neo4j import Record

from domain.knowledge_graph.entities.knowledge_summary import KnowledgeSummary
from domain.knowledge_graph.entities.tag_count import TagCount
from infrastructure.neo4j_store.neo4j_executor import Neo4jExecutor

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


class Neo4jListRepository:
    def __init__(self, executor: Neo4jExecutor) -> None:
        self._executor = executor

    def list_tags(self) -> list[TagCount]:
        return [TagCount(**record.data()) for record in self._executor.read(_LIST_TAGS)]

    def list_notes(
        self, tag: str | None, kind: str | None, limit: int, offset: int
    ) -> list[KnowledgeSummary]:
        records = self._executor.read(_LIST_NOTES, tag=tag, kind=kind, limit=limit, offset=offset)
        return [_to_summary(record) for record in records]

    def list_sources(self, kind: str | None, limit: int, offset: int) -> list[KnowledgeSummary]:
        records = self._executor.read(_LIST_SOURCES, kind=kind, limit=limit, offset=offset)
        return [_to_summary(record) for record in records]


def _to_summary(record: Record) -> KnowledgeSummary:
    updated_at = record["updated_at"]
    return KnowledgeSummary(
        id=record["id"],
        title=record["title"],
        kind=record["kind"],
        updated_at=None if updated_at is None else updated_at.iso_format(),
    )
