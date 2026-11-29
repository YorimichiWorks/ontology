from collections import Counter

from app.domain.knowledge_graph.entities.note import Note
from app.domain.knowledge_graph.entities.source import Source
from app.domain.knowledge_graph.errors import InvalidKnowledgeError
from app.domain.knowledge_graph.ports.knowledge_loader import KnowledgeLoader
from app.domain.knowledge_graph.ports.knowledge_writer import KnowledgeWriter


class ImportKnowledge:
    def __init__(self, loader: KnowledgeLoader, writer: KnowledgeWriter) -> None:
        self._loader = loader
        self._writer = writer

    def execute(self) -> tuple[int, int]:
        """検証してから保存し、資料とノートの件数を返す。"""
        sources, notes = self._loader.load()
        _validate(sources, notes)
        self._writer.save(sources, notes)
        return len(sources), len(notes)


def _validate(sources: list[Source], notes: list[Note]) -> None:
    for kind, items in (("source", sources), ("note", notes)):
        duplicated = [key for key, count in Counter(i.id for i in items).items() if count > 1]
        if duplicated:
            raise InvalidKnowledgeError(f"Duplicate {kind} id: {', '.join(duplicated)}")

    source_ids = {source.id for source in sources}
    note_ids = {note.id for note in notes}
    for note in notes:
        for reference in note.references:
            if reference.source_id not in source_ids:
                raise InvalidKnowledgeError(f"{note.id}: unknown source {reference.source_id}")
        for related in note.related_notes:
            if related not in note_ids:
                raise InvalidKnowledgeError(f"{note.id}: unknown note {related}")
