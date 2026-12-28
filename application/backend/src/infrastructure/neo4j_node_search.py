import re
import threading
import unicodedata

from domain.knowledge_graph.entities.node import Node
from infrastructure.neo4j_store.neo4j_search_repository import Neo4jSearchRepository

# 長い本文の一致より、名前の一致を優先する。
_NAME_BOOST = 3


# 全角・半角形の範囲。索引側の CJKWidthFilter が変換する文字がここにある。
_WIDTH_FORMS = re.compile("[\uff00-\uffef]+")


def _words(name: str) -> list[str]:
    """索引側の cjk アナライザと同じ範囲で正規化し、記号と `_` で区切る。

    アナライザは全角・半角の統一と小文字化だけを行う。検索語に NFKC や casefold を
    全面的に適用すると、`Straße` や `ﬁ` のように索引に残る文字と一致しなくなる。
    Lucene の演算子になる文字は残らない。
    """
    widened = _WIDTH_FORMS.sub(lambda m: unicodedata.normalize("NFKC", m.group()), name)
    return re.findall(r"[^\W_]+", widened.lower())


def _term(word: str) -> str:
    # 1文字の語と英数字の語は、前方一致で探す(cjk は連続する CJK 文字を2文字ずつに分ける)。
    return f"{word}*" if len(word) == 1 or word.isascii() else word


def _field_query(field: str, terms: str, boost: int = 1) -> str:
    return f"{field}:({terms})^{boost}" if boost != 1 else f"{field}:({terms})"


class Neo4jNodeSearch:
    """ID の完全一致か、Neo4j の全文インデックスで起点ノードを探す。"""

    def __init__(self, repository: Neo4jSearchRepository) -> None:
        self._repository = repository
        self._lock = threading.Lock()
        self._prepared = False

    def search(self, name: str, limit: int) -> list[Node]:
        # ID は記号で区切ると無関係なノードも一致するため、全文検索より先に照合する。
        identified = self._repository.find_by_id(name)
        if identified:
            return identified[:limit]
        words = _words(name)
        if not words:
            return []
        self._prepare()

        terms = " ".join(_term(word) for word in words)
        name_query = _field_query("name", terms, _NAME_BOOST)
        return self._repository.search_nodes(
            note_query=f"{name_query} OR {_field_query('body', terms)}",
            source_query=f"{name_query} OR {_field_query('summary', terms)}",
            tag_query=_field_query("name", terms),
            limit=limit,
        )

    def _prepare(self) -> None:
        """プロセスごとに最初の検索で、インデックスを用意する。"""
        if self._prepared:
            return
        with self._lock:
            if not self._prepared:
                self._repository.ensure_search_indexes()
                self._prepared = True
