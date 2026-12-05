from domain.knowledge_graph.entities.node import Node
from domain.knowledge_graph.entities.subgraph import Subgraph
from domain.knowledge_graph.errors import InvalidSearchError
from domain.knowledge_graph.limits import MAX_HOPS, MAX_SEARCH_NAME_LENGTH
from domain.knowledge_graph.ports.graph_repository import GraphRepository
from domain.knowledge_graph.ports.start_node_search import StartNodeSearch

MAX_START_NODES = 20
MAX_NODES = 100


class SearchRelatedNodes:
    def __init__(self, repository: GraphRepository, search: StartNodeSearch, hops: int = 1) -> None:
        if not 1 <= hops <= MAX_HOPS:
            raise ValueError(f"hops must be between 1 and {MAX_HOPS}")
        self._repository = repository
        self._search = search
        self._hops = hops

    def execute(self, name: str) -> Subgraph:
        keyword = name.strip()
        if not keyword:
            raise InvalidSearchError("name must not be blank")
        if len(keyword) > MAX_SEARCH_NAME_LENGTH:
            raise InvalidSearchError(f"name exceeds the limit of {MAX_SEARCH_NAME_LENGTH}")

        # 打ち切りの有無を知るため、上限より1件多く取得する。
        matched = self._search.search(keyword, MAX_START_NODES + 1)
        truncated = len(matched) > MAX_START_NODES
        start_nodes = matched[:MAX_START_NODES]
        nodes = {node.key: node for node in start_nodes}

        frontier = list(nodes)
        for _ in range(self._hops):
            if not frontier:
                break
            remaining = MAX_NODES - len(nodes)
            neighbors = self._repository.find_neighbors(frontier, list(nodes), remaining + 1)
            truncated = truncated or len(neighbors) > remaining
            added = neighbors[:remaining]
            nodes.update({node.key: node for node in added})
            frontier = [node.key for node in added]

        relationships = self._repository.find_relationships(list(nodes)) if nodes else []
        return Subgraph(
            start_keys=tuple(node.key for node in start_nodes),
            nodes=tuple(_hide_source_body(node) for node in nodes.values()),
            relationships=tuple(relationships),
            truncated=truncated,
        )


def _hide_source_body(node: Node) -> Node:
    """以前に登録した資料の原文(body)は DB に残るが、長いため検索結果に含めない。"""
    return node.without_property("body") if "Source" in node.labels else node
