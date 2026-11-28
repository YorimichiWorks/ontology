from app.domain.knowledge_hub.entities.note import Note

_DUMMY_NOTES = (
    Note(
        path="projects/alpha.md",
        title="Project Alpha",
        body="Project Alpha の概要メモ(仮のデータ)。",
        tags=("project",),
    ),
    Note(
        path="people/yamada.md",
        title="山田太郎",
        body="山田太郎のプロフィールメモ(仮のデータ)。",
        tags=("person",),
    ),
    Note(
        path="glossary/ontology.md",
        title="オントロジー",
        body="オントロジーの用語メモ(仮のデータ)。",
        tags=("glossary",),
    ),
)


class InMemoryNoteRepository:
    def __init__(self, notes: tuple[Note, ...] = _DUMMY_NOTES) -> None:
        self._notes = {note.path: note for note in notes}

    def search(self, query: str) -> list[Note]:
        keyword = query.lower()
        return [
            note
            for note in self._notes.values()
            if keyword in f"{note.title} {note.body} {' '.join(note.tags)}".lower()
        ]

    def get(self, path: str) -> Note | None:
        return self._notes.get(path)
