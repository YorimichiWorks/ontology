from unittest.mock import MagicMock

import pytest

from domain.knowledge_graph.errors import InvalidSearchError
from domain.knowledge_graph.use_cases.list_notes import ListNotes
from domain.knowledge_graph.use_cases.list_sources import ListSources
from domain.knowledge_graph.use_cases.list_tags import ListTags


def test_lists_tags_from_port():
    lister = MagicMock()

    assert ListTags(lister).execute() is lister.list_tags.return_value


def test_uses_default_page():
    lister = MagicMock()

    ListNotes(lister).execute()
    ListSources(lister).execute()

    lister.list_notes.assert_called_once_with(None, None, 20, 0)
    lister.list_sources.assert_called_once_with(None, 20, 0)


def test_strips_filters():
    lister = MagicMock()

    ListNotes(lister).execute(" 睡眠 ", " 主張 ", 100, 1)
    ListSources(lister).execute(" 本 ", 1)

    lister.list_notes.assert_called_once_with("睡眠", "主張", 100, 1)
    lister.list_sources.assert_called_once_with("本", 1, 0)


@pytest.mark.parametrize(
    "arguments",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"offset": 1_000_001},
        {"kind": " "},
        {"kind": "a" * 51},
    ],
)
@pytest.mark.parametrize("use_case", [ListNotes, ListSources])
def test_rejects_invalid_arguments(use_case, arguments):
    lister = MagicMock()

    with pytest.raises(InvalidSearchError):
        use_case(lister).execute(**arguments)

    assert not lister.method_calls


@pytest.mark.parametrize("tag", ["", "a" * 51])
def test_rejects_invalid_tag(tag):
    with pytest.raises(InvalidSearchError):
        ListNotes(MagicMock()).execute(tag=tag)
