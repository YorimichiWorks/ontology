from domain.knowledge_graph.entities.knowledge_properties import check_knowledge_id
from domain.knowledge_graph.entities.note_detail import NoteDetail
from domain.knowledge_graph.errors import KnowledgeNotFoundError
from domain.knowledge_graph.ports.knowledge_reader import KnowledgeReader


class GetNote:
    def __init__(self, reader: KnowledgeReader) -> None:
        self._reader = reader

    def execute(self, id: str) -> NoteDetail:
        check_knowledge_id(id)
        note = self._reader.get_note(id)
        if note is None:
            raise KnowledgeNotFoundError(f"Note が見つかりません (id={id})")
        return note
