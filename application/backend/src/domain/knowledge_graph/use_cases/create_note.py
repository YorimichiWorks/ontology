from collections.abc import Sequence

from domain.knowledge_graph.entities.note import Note, Reference
from domain.knowledge_graph.errors import DuplicateKnowledgeError, InvalidKnowledgeError
from domain.knowledge_graph.ports.knowledge_creator import NoteCreator
from domain.knowledge_graph.utils.new_id import new_id


class CreateNote:
    def __init__(self, creator: NoteCreator) -> None:
        self._creator = creator

    def execute(
        self,
        title: str,
        kind: str,
        body: str,
        references: Sequence[Reference] = (),
        tags: Sequence[str] = (),
        related_notes: Sequence[str] = (),
    ) -> str:
        """参照先を確認してからノートを追加し、採番した ID を返す。"""
        note = Note(
            id=new_id("note"),
            title=title.strip(),
            kind=kind.strip(),
            body=body,
            references=tuple(dict.fromkeys(references)),
            tags=tuple(dict.fromkeys(tag.strip() for tag in tags)),
            related_notes=tuple(dict.fromkeys(related_notes)),
        )
        existing_id = self._creator.find_note_id(note.title)
        if existing_id is not None:
            raise DuplicateKnowledgeError(existing_id)
        self._check_targets(note)
        self._creator.add_note(note)
        return note.id

    def _check_targets(self, note: Note) -> None:
        source_ids = {reference.source_id for reference in note.references}
        if source_ids:
            missing = source_ids - self._creator.find_existing_source_ids(source_ids)
            if missing:
                raise InvalidKnowledgeError(f"Unknown source: {', '.join(sorted(missing))}")
        note_ids = set(note.related_notes)
        if note_ids:
            missing = note_ids - self._creator.find_existing_note_ids(note_ids)
            if missing:
                raise InvalidKnowledgeError(f"Unknown note: {', '.join(sorted(missing))}")
