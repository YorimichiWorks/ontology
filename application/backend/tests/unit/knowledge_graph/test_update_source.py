from unittest.mock import Mock

import pytest

from domain.knowledge_graph.entities.source_detail import SourceDetail
from domain.knowledge_graph.errors import (
    DuplicateKnowledgeError,
    InvalidKnowledgeError,
    KnowledgeNotFoundError,
)
from domain.knowledge_graph.ports.knowledge_editor import KnowledgeEditor
from domain.knowledge_graph.use_cases.update_source import UpdateSource


def test_returns_updated_source():
    editor = Mock(spec=KnowledgeEditor)
    detail = SourceDetail("s", "新題", "本", None, None, None, ())
    editor.update_source.return_value = detail
    assert UpdateSource(editor).execute("s", title=" 新題 ", url="") is detail
    editor.update_source.assert_called_once_with("s", {"title": "新題", "url": None})


@pytest.mark.parametrize(
    "error", [DuplicateKnowledgeError("other"), KnowledgeNotFoundError("missing")]
)
def test_propagates_update_errors(error):
    editor = Mock(spec=KnowledgeEditor)
    editor.update_source.side_effect = error
    with pytest.raises(type(error)):
        UpdateSource(editor).execute("s", title="新題")


def test_rejects_invalid_source_before_edit():
    editor = Mock(spec=KnowledgeEditor)
    with pytest.raises(InvalidKnowledgeError):
        UpdateSource(editor).execute("s", title=" ")
    editor.update_source.assert_not_called()
