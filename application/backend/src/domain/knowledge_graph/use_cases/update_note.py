from domain.knowledge_graph.entities.knowledge_properties import check_knowledge_id
from domain.knowledge_graph.entities.note import Note
from domain.knowledge_graph.ports.knowledge_editor import KnowledgeEditor


class UpdateNote:
    def __init__(self, editor: KnowledgeEditor) -> None:
        self._editor = editor

    def execute(
        self, id: str, title: str | None = None, kind: str | None = None, body: str | None = None
    ) -> None:
        check_knowledge_id(id)
        self._editor.update("Note", id, Note.build_update_changes(title, kind, body))
