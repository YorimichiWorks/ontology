from collections.abc import Collection

from domain.knowledge_graph.errors import InvalidKnowledgeError
from domain.knowledge_graph.ports.note_targets import NoteTargetFinder
from domain.knowledge_graph.utils.find_missing_ids import find_missing_ids


def check_note_targets(
    finder: NoteTargetFinder, source_ids: Collection[str], note_ids: Collection[str]
) -> None:
    """ノートの参照先と関連先がすべて登録済みであることを確認する。"""
    if source_ids:
        missing = find_missing_ids(source_ids, finder.find_existing_source_ids(source_ids))
        if missing:
            raise InvalidKnowledgeError(f"Unknown source: {', '.join(missing)}")
    if note_ids:
        missing = find_missing_ids(note_ids, finder.find_existing_note_ids(note_ids))
        if missing:
            raise InvalidKnowledgeError(f"Unknown note: {', '.join(missing)}")
