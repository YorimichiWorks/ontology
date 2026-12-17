from domain.knowledge_graph.entities.node import Node
from domain.line_bot.entities.knowledge_hit import KnowledgeHit
from infrastructure.node_knowledge_finder import NodeKnowledgeFinder


class _FakeSearch:
    def __init__(self, nodes: list[Node]) -> None:
        self._nodes = nodes
        self.calls: list[tuple[str, int]] = []

    def search(self, name: str, limit: int) -> list[Node]:
        self.calls.append((name, limit))
        return self._nodes


def test_converts_nodes_by_kind():
    search = _FakeSearch(
        [
            Node("1", ("Note",), {"name": "N", "body": "本文"}),
            Node("2", ("Source",), {"name": "S", "summary": "要約", "body": "原文"}),
            Node("3", ("Tag",), {"name": "T"}),
        ]
    )
    assert NodeKnowledgeFinder(search).find("k", 5) == [
        KnowledgeHit("ノート", "N", "本文"),
        KnowledgeHit("資料", "S", "要約"),
        KnowledgeHit("タグ", "T", ""),
    ]
    assert search.calls == [("k", 5)]
