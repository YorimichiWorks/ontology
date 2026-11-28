from typing import Protocol

from app.domain.knowledge_hub.entities.note import Note


class NoteRepository(Protocol):
    def search(self, query: str) -> list[Note]: ...

    def get(self, path: str) -> Note | None: ...
