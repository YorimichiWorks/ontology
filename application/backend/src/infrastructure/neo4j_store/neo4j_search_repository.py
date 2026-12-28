from collections.abc import Collection

from neo4j import Record
from neo4j.time import DateTime

from domain.knowledge_graph.entities.node import Node
from domain.knowledge_graph.entities.relationship import Relationship
from infrastructure.neo4j_store.neo4j_executor import Neo4jExecutor

_INDEX_TIMEOUT_SECONDS = 60

# 全文インデックスは、資料の原文(body)を含めないよう、ラベルごとに分ける。
_FULLTEXT_INDEXES = (
    "CREATE FULLTEXT INDEX note_search IF NOT EXISTS FOR (n:Note) ON EACH [n.name, n.body] "
    "OPTIONS {indexConfig: {`fulltext.analyzer`: 'cjk'}}",
    "CREATE FULLTEXT INDEX source_search IF NOT EXISTS FOR (n:Source) ON EACH [n.name, n.summary] "
    "OPTIONS {indexConfig: {`fulltext.analyzer`: 'cjk'}}",
    "CREATE FULLTEXT INDEX tag_search IF NOT EXISTS FOR (n:Tag) ON EACH [n.name] "
    "OPTIONS {indexConfig: {`fulltext.analyzer`: 'cjk'}}",
)
_AWAIT_INDEXES = "CALL db.awaitIndexes($timeout)"

_SEARCH_NODES = """
CALL () {
  CALL db.index.fulltext.queryNodes('note_search', $note_query) YIELD node, score
  RETURN node, score
  UNION
  CALL db.index.fulltext.queryNodes('source_search', $source_query) YIELD node, score
  RETURN node, score
  UNION
  CALL db.index.fulltext.queryNodes('tag_search', $tag_query) YIELD node, score
  RETURN node, score
}
RETURN elementId(node) AS key, labels(node) AS labels, properties(node) AS properties
ORDER BY score DESC, node.name, key
LIMIT $limit
"""

# 一意制約の索引で引けるよう、ラベルごとに分ける。
_FIND_BY_ID = """
MATCH (node:Note {id: $id})
RETURN elementId(node) AS key, labels(node) AS labels, properties(node) AS properties
UNION
MATCH (node:Source {id: $id})
RETURN elementId(node) AS key, labels(node) AS labels, properties(node) AS properties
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

    def ensure_search_indexes(self) -> None:
        """全文インデックスを用意し、検索できる状態になるまで待つ。"""
        self._executor.ensure_indexes(_FULLTEXT_INDEXES, _AWAIT_INDEXES, _INDEX_TIMEOUT_SECONDS)

    def search_nodes(
        self, note_query: str, source_query: str, tag_query: str, limit: int
    ) -> list[Node]:
        """全文インデックスで、関連度が高い順にノードを返す。同点は名前の順にする。"""
        records = self._executor.read(
            _SEARCH_NODES,
            note_query=note_query,
            source_query=source_query,
            tag_query=tag_query,
            limit=limit,
        )
        return [_to_node(record) for record in records]

    def find_by_id(self, node_id: str) -> list[Node]:
        """ID が完全に一致するノートと資料を返す。"""
        return [_to_node(record) for record in self._executor.read(_FIND_BY_ID, id=node_id)]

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
