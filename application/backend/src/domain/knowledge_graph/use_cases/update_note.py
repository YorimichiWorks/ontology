from domain.knowledge_graph.entities.knowledge_properties import check_knowledge_id
from domain.knowledge_graph.entities.note import Note, NoteUpdate
from domain.knowledge_graph.entities.note_detail import NoteDetail
from domain.knowledge_graph.ports.knowledge_editor import NoteEditor
from domain.knowledge_graph.ports.note_targets import NoteTargetFinder
from domain.knowledge_graph.use_cases.check_note_targets import check_note_targets


class UpdateNote:
    def __init__(self, editor: NoteEditor) -> None:
        self._editor = editor

    def execute(self, id: str, update: NoteUpdate) -> NoteDetail:
        """指定した項目だけを更新する。"""
        check_knowledge_id(id)
        changes = Note.build_update_changes(update.title, update.kind, update.body)
        links = Note.build_link_changes(id, update)

        def validate(finder: NoteTargetFinder) -> None:
            check_note_targets(
                finder,
                {r.source_id for r in (*(links.references or ()), *links.add_references)},
                {*(links.related_notes or ()), *links.add_related_notes},
            )

        return self._editor.update_note(id, changes, links, validate)
