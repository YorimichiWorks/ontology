from unittest.mock import MagicMock

import pytest

from domain.knowledge_graph.errors import InvalidKnowledgeError, KnowledgeNotFoundError
from domain.knowledge_graph.use_cases.get_note import GetNote
from domain.knowledge_graph.use_cases.get_source import GetSource


def test_returns_note_from_port():
    reader = MagicMock()

    assert GetNote(reader).execute("note-1") is reader.get_note.return_value
    reader.get_note.assert_called_once_with("note-1")


def test_returns_source_from_port():
    reader = MagicMock()

    assert GetSource(reader).execute("source-1") is reader.get_source.return_value


@pytest.mark.parametrize(("use_case", "method"), [(GetNote, "get_note"), (GetSource, "get_source")])
def test_raises_when_missing(use_case, method):
    reader = MagicMock()
    getattr(reader, method).return_value = None

    with pytest.raises(KnowledgeNotFoundError):
        use_case(reader).execute("x")


@pytest.mark.parametrize("use_case", [GetNote, GetSource])
def test_rejects_blank_id(use_case):
    reader = MagicMock()

    with pytest.raises(InvalidKnowledgeError):
        use_case(reader).execute(" ")

    assert not reader.method_calls
