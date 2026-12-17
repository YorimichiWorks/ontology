from domain.knowledge_graph.entities.node import Node
from domain.knowledge_graph.ports.start_node_search import StartNodeSearch
from domain.line_bot.entities.knowledge_hit import KnowledgeHit

_KIND_LABELS = (("Note", "ノート"), ("Source", "資料"), ("Tag", "タグ"))
# 抜粋に使う項目。ノートは本文、資料は要約。
_EXCERPT_PROPERTIES = {"Note": "body", "Source": "summary"}


def _to_hit(node: Node) -> KnowledgeHit:
    label, kind = next(
        ((label, kind) for label, kind in _KIND_LABELS if label in node.labels),
        ("", ""),
    )
    excerpt = node.properties.get(_EXCERPT_PROPERTIES.get(label, ""))
    return KnowledgeHit(
        kind=kind,
        title=str(node.properties.get("name", "")),
        excerpt=excerpt if isinstance(excerpt, str) else "",
    )


class NodeKnowledgeFinder:
    """ナレッジ検索(BM25)の起点ノードを、LINE 向けの検索結果にする。"""

    def __init__(self, search: StartNodeSearch) -> None:
        self._search = search

    def find(self, keyword: str, limit: int) -> list[KnowledgeHit]:
        return [_to_hit(node) for node in self._search.search(keyword, limit)]
