from dataclasses import dataclass

from app.domain.knowledge_hub.use_cases.read_note import ReadNote
from app.domain.knowledge_hub.use_cases.search_notes import SearchNotes
from app.infrastructure.in_memory_note_repository import InMemoryNoteRepository


@dataclass(frozen=True)
class Container:
    search_notes: SearchNotes
    read_note: ReadNote


def build_container() -> Container:
    repository = InMemoryNoteRepository()
    return Container(
        search_notes=SearchNotes(repository),
        read_note=ReadNote(repository),
    )
