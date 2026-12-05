from collections.abc import Sequence
from typing import Any, Literal, Protocol

from domain.knowledge_graph.ports.note_targets import NoteTargetFinder

KnowledgeLabel = Literal["Note", "Source"]


class KnowledgeEditor(Protocol):
    def update(self, label: KnowledgeLabel, id: str, changes: dict[str, str | None]) -> None: ...

    def delete_note(self, id: str) -> None: ...

    def delete_source(self, id: str, force: bool) -> None: ...

    def delete_tag(self, name: str, force: bool) -> None: ...


class NoteEditor(NoteTargetFinder, Protocol):
    def update_note(
        self, id: str, changes: dict[str, str | None], links: dict[str, Sequence[Any]]
    ) -> None:
        """プロパティと、links に含まれる種類のリレーションを1回で置き換える。

        links のキーは references / tags / related_notes。含まれない種類は変更しない。
        未登録のタグは作成する。ノートが存在しなければ KnowledgeNotFoundError を送出する。
        """
        ...
