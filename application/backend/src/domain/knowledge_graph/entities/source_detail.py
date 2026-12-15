from dataclasses import dataclass

from domain.knowledge_graph.entities.linked_knowledge import LinkedKnowledge


@dataclass(frozen=True)
class SourceDetail:
    """資料1件の表示用の内容。この資料を参照するノートを含む。"""

    id: str
    title: str
    kind: str
    url: str | None
    summary: str | None
    updated_at: str | None
    referenced_by: tuple[LinkedKnowledge, ...]
