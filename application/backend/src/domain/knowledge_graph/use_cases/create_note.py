from collections.abc import Sequence

from domain.knowledge_graph.entities.note import Note, Reference
from domain.knowledge_graph.errors import DuplicateKnowledgeError
from domain.knowledge_graph.ports.knowledge_creator import NoteCreator
from domain.knowledge_graph.use_cases.check_note_targets import check_note_targets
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
        check_note_targets(
            self._creator,
            {reference.source_id for reference in note.references},
            note.related_notes,
        )
        self._creator.add_note(note)
        return note.id
