from collections.abc import Collection, Sequence

from neo4j import Record
from neo4j.time import DateTime

from domain.knowledge_graph.entities.node import Node
from domain.knowledge_graph.entities.relationship import Relationship
from infrastructure.neo4j_store.neo4j_executor import Neo4jExecutor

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


class Neo4jSearchRepository:
    def __init__(self, executor: Neo4jExecutor) -> None:
        self._executor = executor

    def list_search_documents(self) -> dict[str, tuple[str, str]]:
        """ノードごとの名前と、名前以外の検索対象の文章を返す。"""
        return {
            record["key"]: (record["name"], record["text"] or "")
            for record in self._executor.read(_LIST_SEARCH_DOCUMENTS)
        }

    def find_by_keys(self, keys: Sequence[str]) -> list[Node]:
        if not keys:
            return []
        nodes = {
            record["key"]: _to_node(record)
            for record in self._executor.read(_FIND_BY_KEYS, keys=list(keys))
        }
        return [nodes[key] for key in keys if key in nodes]

    def find_neighbors(
        self, keys: Collection[str], excluded_keys: Collection[str], limit: int
    ) -> list[Node]:
        records = self._executor.read(
            _FIND_NEIGHBORS, keys=list(keys), excluded_keys=list(excluded_keys), limit=limit
        )
        return [_to_node(record) for record in records]

    def find_relationships(self, keys: Collection[str]) -> list[Relationship]:
        records = self._executor.read(_FIND_RELATIONSHIPS, keys=list(keys))
        return [Relationship(**record.data()) for record in records]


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
