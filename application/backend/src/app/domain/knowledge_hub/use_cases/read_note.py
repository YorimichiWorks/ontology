from app.domain.knowledge_hub.entities.note import Note
from app.domain.knowledge_hub.errors import NoteNotFoundError
from app.domain.knowledge_hub.ports.note_repository import NoteRepository


class ReadNote:
    def __init__(self, repository: NoteRepository) -> None:
        self._repository = repository

    def execute(self, path: str) -> Note:
        note = self._repository.get(path)
        if note is None:
            raise NoteNotFoundError(path)
        return note
