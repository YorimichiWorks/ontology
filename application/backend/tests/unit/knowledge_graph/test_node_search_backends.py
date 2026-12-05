from unittest.mock import Mock

from fakes import node

from infrastructure.bm25_node_search import Bm25NodeSearch
from infrastructure.neo4j_graph_repository import Neo4jGraphRepository


def _repository(names: dict[str, str]) -> Mock:
    repository = Mock(spec=Neo4jGraphRepository)
    repository.list_search_names.return_value = names
    repository.find_by_keys.side_effect = lambda keys: [node(key, name=names[key]) for key in keys]
    return repository


def test_bm25_ranks_japanese_names_and_respects_limit():
    repository = _repository({"a": "朝", "b": "朝食の記録", "c": "朝食", "d": "読書"})
    search = Bm25NodeSearch(repository)

    assert [result.key for result in search.search("朝食", 1)] == ["c"]
    assert search.search("玄米", 20) == []
    assert [result.key for result in search.search("朝", 20)] == ["a", "c", "b"]
