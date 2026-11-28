import pytest

from app.domain.knowledge_hub.errors import NoteNotFoundError
from app.domain.knowledge_hub.use_cases.read_note import ReadNote
from app.domain.knowledge_hub.use_cases.search_notes import SearchNotes
from app.infrastructure.in_memory_note_repository import InMemoryNoteRepository


def test_search_notes_returns_matches():
    notes = SearchNotes(InMemoryNoteRepository()).execute("alpha")
    assert [n.path for n in notes] == ["projects/alpha.md"]


def test_read_note_raises_when_missing():
    with pytest.raises(NoteNotFoundError):
        ReadNote(InMemoryNoteRepository()).execute("missing.md")
