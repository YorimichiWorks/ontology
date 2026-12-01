from domain.knowledge_graph.ports.knowledge_editor import KnowledgeEditor
from domain.knowledge_graph.utils.edit_validation import check_knowledge_id


class DeleteSource:
    def __init__(self, editor: KnowledgeEditor) -> None:
        self._editor = editor

    def execute(self, id: str, force: bool = False) -> None:
        check_knowledge_id(id)
        self._editor.delete_source(id, force)
