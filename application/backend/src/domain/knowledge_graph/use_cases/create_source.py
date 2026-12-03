from domain.knowledge_graph.entities.source import Source
from domain.knowledge_graph.errors import DuplicateKnowledgeError
from domain.knowledge_graph.ports.knowledge_creator import SourceCreator
from domain.knowledge_graph.utils.new_id import new_id


class CreateSource:
    def __init__(self, creator: SourceCreator) -> None:
        self._creator = creator

    def execute(
        self,
        title: str,
        kind: str,
        body: str,
        url: str | None = None,
        summary: str | None = None,
    ) -> str:
        """資料を追加し、採番した ID を返す。"""
        source = Source(
            id=new_id("source"),
            title=title.strip(),
            kind=kind.strip(),
            body=body,
            url=(url or "").strip() or None,
            summary=(summary or "").strip() or None,
        )
        existing_id = self._creator.find_source_id(source.title)
        if existing_id is not None:
            raise DuplicateKnowledgeError(existing_id)
        self._creator.add_source(source)
        return source.id
