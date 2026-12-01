from domain.knowledge_graph.limits import MAX_NOTE_BODY_LENGTH
from domain.knowledge_graph.ports.knowledge_editor import KnowledgeEditor
from domain.knowledge_graph.utils.edit_validation import build_update_changes, check_knowledge_id


class UpdateNote:
    def __init__(self, editor: KnowledgeEditor) -> None:
        self._editor = editor

    def execute(
        self, id: str, title: str | None = None, kind: str | None = None, body: str | None = None
    ) -> None:
        check_knowledge_id(id)
        self._editor.update(
            "Note", id, build_update_changes(title, kind, body, MAX_NOTE_BODY_LENGTH)
        )
