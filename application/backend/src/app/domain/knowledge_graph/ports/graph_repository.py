from collections.abc import Collection
from typing import Protocol

from app.domain.knowledge_graph.entities.node import Node
from app.domain.knowledge_graph.entities.relationship import Relationship


class GraphRepository(Protocol):
    def find_by_name(self, name: str, limit: int) -> list[Node]:
        """名前に name を含むノードを、大文字と小文字を区別せずに返す。"""
        ...

    def find_neighbors(
        self, keys: Collection[str], excluded_keys: Collection[str], limit: int
    ) -> list[Node]:
        """keys のいずれかに直接つながるノードを、向きを問わず重複なく返す。"""
        ...

    def find_relationships(self, keys: Collection[str]) -> list[Relationship]:
        """両端が keys に含まれるリレーションを返す。"""
        ...
