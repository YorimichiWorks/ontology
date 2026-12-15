from domain.knowledge_graph.entities.knowledge_properties import check_knowledge_id
from domain.knowledge_graph.entities.source_detail import SourceDetail
from domain.knowledge_graph.errors import KnowledgeNotFoundError
from domain.knowledge_graph.ports.knowledge_reader import KnowledgeReader


class GetSource:
    def __init__(self, reader: KnowledgeReader) -> None:
        self._reader = reader

    def execute(self, id: str) -> SourceDetail:
        check_knowledge_id(id)
        source = self._reader.get_source(id)
        if source is None:
            raise KnowledgeNotFoundError(f"Source が見つかりません (id={id})")
        return source
