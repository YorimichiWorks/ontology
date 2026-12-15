from dataclasses import dataclass

from domain.knowledge_graph.entities.linked_knowledge import LinkedKnowledge


@dataclass(frozen=True)
class ReferenceDetail:
    """ノートが参照する資料。表示のため、資料のタイトルを持つ。"""

    source_id: str
    title: str
    location: str | None


@dataclass(frozen=True)
class NoteDetail:
    """本文とリレーションを含む、ノート1件の表示用の内容。"""

    id: str
    title: str
    kind: str
    body: str
    updated_at: str | None
    references: tuple[ReferenceDetail, ...]
    tags: tuple[str, ...]
    related_notes: tuple[LinkedKnowledge, ...]
