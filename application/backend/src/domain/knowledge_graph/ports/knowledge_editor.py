from collections.abc import Callable
from typing import Literal, Protocol

from domain.knowledge_graph.entities.note import NoteLinkChanges
from domain.knowledge_graph.entities.note_detail import NoteDetail
from domain.knowledge_graph.entities.source_detail import SourceDetail
from domain.knowledge_graph.ports.note_targets import NoteTargetFinder

KnowledgeLabel = Literal["Note", "Source"]


class KnowledgeEditor(Protocol):
    def update_source(self, id: str, changes: dict[str, str | None]) -> SourceDetail: ...

    def delete_note(self, id: str) -> None: ...

    def delete_source(self, id: str, force: bool) -> None: ...

    def delete_tag(self, name: str, force: bool) -> None: ...


class NoteEditor(Protocol):
    def update_note(
        self,
        id: str,
        changes: dict[str, str | None],
        links: NoteLinkChanges,
        validate: Callable[[NoteTargetFinder], None],
    ) -> NoteDetail:
        """同一トランザクションで validate による関連先の確認、更新、詳細取得を行う。

        None の種類は変更せず、空タプルの種類は全件削除する。
        add_* と remove_* は差分として適用し、追加済みの追加と未付与の削除は何もしない。
        差分の反映後に件数の上限を超える場合は InvalidKnowledgeError を送出し、何も変更しない。
        未登録のタグは作成する。ノートが存在しなければ KnowledgeNotFoundError を送出する。
        """
        ...
