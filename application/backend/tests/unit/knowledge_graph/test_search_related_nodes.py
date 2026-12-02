import pytest
from fakes import InMemoryGraphRepository, link, node

from domain.knowledge_graph.errors import InvalidSearchError
from domain.knowledge_graph.limits import MAX_SEARCH_NAME_LENGTH
from domain.knowledge_graph.use_cases.search_related_nodes import (
    MAX_NODES,
    MAX_START_NODES,
    SearchRelatedNodes,
)


def _use_case(repository: InMemoryGraphRepository) -> SearchRelatedNodes:
    return SearchRelatedNodes(repository, repository)


def _chain() -> SearchRelatedNodes:
    # a -> b <- c -> d
    return _use_case(
        InMemoryGraphRepository(
            [node("Alpha"), node("b"), node("c"), node("d")],
            [link("Alpha", "b"), link("c", "b"), link("c", "d")],
        )
    )


@pytest.mark.parametrize(
    ("hops", "expected"),
    [
        (1, {"Alpha", "b"}),
        (2, {"Alpha", "b", "c"}),
        (3, {"Alpha", "b", "c", "d"}),
    ],
)
def test_follows_both_directions_up_to_hops(hops, expected):
    result = _chain().execute("alp", hops)

    assert result.start_keys == ("Alpha",)
    assert {n.key for n in result.nodes} == expected
    assert len(result.relationships) == len(expected) - 1
    assert result.truncated is False


def test_returns_empty_result_when_nothing_matches():
    result = _chain().execute("zzz")

    assert result.nodes == ()
    assert result.relationships == ()


@pytest.mark.parametrize(("name", "hops"), [(" ", 1), ("a", 0), ("a", 4)])
def test_rejects_invalid_conditions(name, hops):
    with pytest.raises(InvalidSearchError):
        _chain().execute(name, hops)


def test_limits_name_length():
    _chain().execute("a" * MAX_SEARCH_NAME_LENGTH)

    with pytest.raises(InvalidSearchError):
        _chain().execute("a" * (MAX_SEARCH_NAME_LENGTH + 1))


def test_hides_body_of_sources_only():
    use_case = _use_case(
        InMemoryGraphRepository(
            [node("book", "Source", body="原文"), node("memo", body="本文")],
            [link("memo", "book")],
        )
    )

    result = use_case.execute("memo")

    bodies = {n.key: n.properties.get("body") for n in result.nodes}
    assert bodies == {"book": None, "memo": "本文"}


@pytest.mark.parametrize(
    ("count", "truncated"),
    [(MAX_NODES - 1, False), (MAX_NODES, True)],
)
def test_limits_number_of_nodes(count, truncated):
    others = [node(f"n{i}") for i in range(count)]
    use_case = _use_case(
        InMemoryGraphRepository(
            [node("hub"), *others], [link("hub", other.key) for other in others]
        )
    )

    result = use_case.execute("hub")

    assert len(result.nodes) == min(count + 1, MAX_NODES)
    assert result.truncated is truncated


def test_limits_number_of_start_nodes():
    nodes = [node(f"same{i}") for i in range(MAX_START_NODES + 1)]
    result = _use_case(InMemoryGraphRepository(nodes, [])).execute("same")

    assert len(result.start_keys) == MAX_START_NODES
    assert result.truncated is True
