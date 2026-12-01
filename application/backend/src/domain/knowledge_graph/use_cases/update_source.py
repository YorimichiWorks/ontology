from domain.knowledge_graph.limits import MAX_SOURCE_BODY_LENGTH, MAX_URL_LENGTH
from domain.knowledge_graph.ports.knowledge_editor import KnowledgeEditor
from domain.knowledge_graph.utils.check_limit import check_limit
from domain.knowledge_graph.utils.edit_validation import build_update_changes, check_knowledge_id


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
    ) -> None:
        check_knowledge_id(id)
        changes = build_update_changes(title, kind, body, MAX_SOURCE_BODY_LENGTH)
        if url is not None:
            check_limit("url", url, MAX_URL_LENGTH)
            changes["url"] = url.strip() or None
        self._editor.update("Source", id, changes)
