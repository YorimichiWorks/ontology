from unittest.mock import Mock

from fakes import node

from infrastructure.bm25_node_search import Bm25NodeSearch
from infrastructure.neo4j_store.neo4j_search_repository import Neo4jSearchRepository


def _search(documents: dict[str, tuple[str, str]]) -> Bm25NodeSearch:
    repository = Mock(spec=Neo4jSearchRepository)
    repository.list_search_documents.return_value = documents
    repository.find_by_keys.side_effect = lambda keys: [node(key) for key in keys]
    return Bm25NodeSearch(repository)


def test_ranks_japanese_names_and_respects_limit():
    search = _search(
        {"a": ("朝", ""), "b": ("朝食の記録", ""), "c": ("朝食", ""), "d": ("読書", "")}
    )

    assert [result.key for result in search.search("朝食", 1)] == ["c"]
    assert search.search("玄米", 20) == []
    assert [result.key for result in search.search("朝", 20)] == ["a", "c", "b"]


def test_matches_text_and_ranks_name_matches_first():
    search = _search(
        {
            "text": ("読書", "朝食の後に読む。朝食は大事。"),
            "name": ("朝食", ""),
            "other": ("運動", "夜に走る"),
        }
    )

    assert [result.key for result in search.search("朝食", 20)] == ["name", "text"]


def test_returns_nothing_for_empty_graph_or_symbol_only_query():
    assert _search({}).search("朝食", 20) == []
    assert _search({"a": ("朝食", "")}).search("!?", 20) == []
