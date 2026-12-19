from typing import Literal, Protocol

from domain.knowledge_graph.entities.note import NoteLinkChanges
from domain.knowledge_graph.ports.note_targets import NoteTargetFinder

KnowledgeLabel = Literal["Note", "Source"]


class KnowledgeEditor(Protocol):
    def update(self, label: KnowledgeLabel, id: str, changes: dict[str, str | None]) -> None: ...

    def delete_note(self, id: str) -> None: ...

    def delete_source(self, id: str, force: bool) -> None: ...

    def delete_tag(self, name: str, force: bool) -> None: ...


class NoteEditor(NoteTargetFinder, Protocol):
    def update_note(self, id: str, changes: dict[str, str | None], links: NoteLinkChanges) -> None:
        """プロパティと、指定された種類のリレーションを1回で置き換える。

        None の種類は変更せず、空タプルの種類は全件削除する。
        未登録のタグは作成する。ノートが存在しなければ KnowledgeNotFoundError を送出する。
        """
        ...
