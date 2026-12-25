from collections.abc import Sequence

from domain.knowledge_graph.entities.knowledge_properties import check_knowledge_id
from domain.knowledge_graph.entities.note import Note, Reference
from domain.knowledge_graph.ports.knowledge_editor import NoteEditor
from domain.knowledge_graph.use_cases.check_note_targets import check_note_targets


class UpdateNote:
    def __init__(self, editor: NoteEditor) -> None:
        self._editor = editor

    def execute(
        self,
        id: str,
        title: str | None = None,
        kind: str | None = None,
        body: str | None = None,
        references: Sequence[Reference] | None = None,
        tags: Sequence[str] | None = None,
        related_notes: Sequence[str] | None = None,
        *,
        add_references: Sequence[Reference] | None = None,
        remove_references: Sequence[str] | None = None,
        add_tags: Sequence[str] | None = None,
        remove_tags: Sequence[str] | None = None,
        add_related_notes: Sequence[str] | None = None,
        remove_related_notes: Sequence[str] | None = None,
    ) -> None:
        """指定した項目だけを更新する。

        リレーションは、一覧を渡した種類は置き換え、add_* と remove_* は差分として適用する。
        """
        check_knowledge_id(id)
        changes = Note.build_update_changes(title, kind, body)
        links = Note.build_link_changes(
            id,
            references,
            tags,
            related_notes,
            add_references=add_references or (),
            remove_references=remove_references or (),
            add_tags=add_tags or (),
            remove_tags=remove_tags or (),
            add_related_notes=add_related_notes or (),
            remove_related_notes=remove_related_notes or (),
        )
        check_note_targets(
            self._editor,
            {r.source_id for r in (*(links.references or ()), *links.add_references)},
            {*(links.related_notes or ()), *links.add_related_notes},
        )
        self._editor.update_note(id, changes, links)
