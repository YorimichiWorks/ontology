from typing import Protocol

from domain.knowledge_graph.entities.node import Node


class StartNodeSearch(Protocol):
    def search(self, name: str, limit: int) -> list[Node]:
        """検索語との関連度が高い順に起点ノードを返す。"""
        ...
