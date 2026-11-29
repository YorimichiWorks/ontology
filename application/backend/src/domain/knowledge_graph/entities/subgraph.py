from dataclasses import dataclass

from domain.knowledge_graph.entities.node import Node
from domain.knowledge_graph.entities.relationship import Relationship


@dataclass(frozen=True)
class Subgraph:
    start_keys: tuple[str, ...]
    nodes: tuple[Node, ...]
    relationships: tuple[Relationship, ...]
    truncated: bool
