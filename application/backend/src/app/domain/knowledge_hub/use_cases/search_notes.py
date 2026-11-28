from app.domain.knowledge_hub.entities.note import Note
from app.domain.knowledge_hub.ports.note_repository import NoteRepository


class SearchNotes:
    def __init__(self, repository: NoteRepository) -> None:
        self._repository = repository

    def execute(self, query: str) -> list[Note]:
        return self._repository.search(query.strip())
