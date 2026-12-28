from unittest.mock import Mock

from fakes import node

from infrastructure.neo4j_node_search import Neo4jNodeSearch
from infrastructure.neo4j_store.neo4j_search_repository import Neo4jSearchRepository


def _search() -> tuple[Neo4jNodeSearch, Mock]:
    repository = Mock(spec=Neo4jSearchRepository)
    repository.find_by_id.return_value = []
    repository.search_nodes.return_value = [node("a")]
    return Neo4jNodeSearch(repository), repository


def test_builds_queries_per_label_with_boosted_names():
    search, repository = _search()

    assert search.search("朝食 Python", 5) == [node("a")]

    repository.search_nodes.assert_called_once_with(
        note_query="name:(朝食 python*)^3 OR body:(朝食 python*)",
        source_query="name:(朝食 python*)^3 OR summary:(朝食 python*)",
        tag_query="name:(朝食 python*)",
        limit=5,
    )


def test_normalizes_and_removes_lucene_syntax():
    search, repository = _search()

    search.search('Ｐｙ_th "(a:b)" ~*?\\', 20)

    assert repository.search_nodes.call_args.kwargs["tag_query"] == ("name:(py* th* a* b*)")


def test_keeps_characters_the_index_analyzer_does_not_fold():
    search, repository = _search()

    search.search("Straße ﬁle ｶﾞｲﾄﾞ", 20)

    assert repository.search_nodes.call_args.kwargs["tag_query"] == ("name:(straße ﬁle ガイド)")


def test_single_character_uses_prefix_match():
    search, repository = _search()

    search.search("朝", 20)

    assert repository.search_nodes.call_args.kwargs["tag_query"] == "name:(朝*)"


def test_symbol_only_query_does_not_touch_the_database():
    search, repository = _search()

    assert search.search("!?", 20) == []

    repository.ensure_search_indexes.assert_not_called()
    repository.search_nodes.assert_not_called()


def test_prepares_indexes_once():
    search, repository = _search()

    search.search("朝食", 20)
    search.search("読書", 20)

    repository.ensure_search_indexes.assert_called_once_with()


def test_id_match_returns_only_that_node():
    search, repository = _search()
    repository.find_by_id.return_value = [node("b")]

    assert search.search("note-3f2a", 20) == [node("b")]

    repository.find_by_id.assert_called_once_with("note-3f2a")
    repository.ensure_search_indexes.assert_not_called()
    repository.search_nodes.assert_not_called()
