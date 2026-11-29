from app.domain.knowledge_graph.entities.node import Node
from app.domain.knowledge_graph.entities.relationship import Relationship


class InMemoryGraphRepository:
    def __init__(self, nodes: list[Node], relationships: list[Relationship]) -> None:
        self._nodes = nodes
        self._relationships = relationships

    def find_by_name(self, name, limit):
        keyword = name.lower()
        return [n for n in self._nodes if keyword in n.properties["name"].lower()][:limit]

    def find_neighbors(self, keys, excluded_keys, limit):
        linked = {r.end_key for r in self._relationships if r.start_key in keys}
        linked |= {r.start_key for r in self._relationships if r.end_key in keys}
        return [n for n in self._nodes if n.key in linked - set(excluded_keys)][:limit]

    def find_relationships(self, keys):
        return [r for r in self._relationships if r.start_key in keys and r.end_key in keys]


def node(key: str, label: str = "Note", **properties) -> Node:
    return Node(key=key, labels=(label,), properties={"name": key, **properties})


def link(start: str, end: str) -> Relationship:
    return Relationship(start_key=start, type="RELATED_TO", end_key=end, properties={})
