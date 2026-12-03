from domain.knowledge_graph.entities.knowledge_properties import check_knowledge_id
from domain.knowledge_graph.entities.source import Source
from domain.knowledge_graph.ports.knowledge_editor import KnowledgeEditor


class UpdateSource:
    def __init__(self, editor: KnowledgeEditor) -> None:
        self._editor = editor

    def execute(
        self,
        id: str,
        title: str | None = None,
        kind: str | None = None,
        body: str | None = None,
        url: str | None = None,
        summary: str | None = None,
    ) -> None:
        check_knowledge_id(id)
        changes = Source.build_update_changes(title, kind, body, url, summary)
        self._editor.update("Source", id, changes)
