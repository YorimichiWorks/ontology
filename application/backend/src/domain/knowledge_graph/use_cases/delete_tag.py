from domain.knowledge_graph.entities.knowledge_properties import check_required_text
from domain.knowledge_graph.limits import MAX_TAG_LENGTH
from domain.knowledge_graph.ports.knowledge_editor import KnowledgeEditor


class DeleteTag:
    def __init__(self, editor: KnowledgeEditor) -> None:
        self._editor = editor

    def execute(self, name: str, force: bool = False) -> None:
        # 保存時と同じく、前後の空白を除いた名前で扱う。
        stripped = name.strip()
        check_required_text("tag", stripped, MAX_TAG_LENGTH)
        self._editor.delete_tag(stripped, force)
