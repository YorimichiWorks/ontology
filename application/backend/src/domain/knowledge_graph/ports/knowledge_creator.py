from collections.abc import Collection, Sequence
from typing import Protocol

from domain.knowledge_graph.entities.note import Note
from domain.knowledge_graph.entities.source import Source


class SourceCreator(Protocol):
    def find_source_id(self, title: str) -> str | None:
        """タイトルが一致する資料の ID を返す。"""
        ...

    def add_source(self, source: Source) -> None:
        """新しい資料を追加する。既存の資料は変更しない。"""
        ...


class NoteCreator(Protocol):
    def find_note_id(self, title: str) -> str | None:
        """タイトルが一致するノートの ID を返す。"""
        ...

    def find_existing_source_ids(self, ids: Collection[str]) -> set[str]:
        """ids のうち、登録されている資料の ID を返す。"""
        ...

    def find_existing_note_ids(self, ids: Collection[str]) -> set[str]:
        """ids のうち、登録されているノートの ID を返す。"""
        ...

    def add_note(self, note: Note) -> None:
        """新しいノートを、参照・タグ・関連とともに追加する。未登録のタグは作成する。"""
        ...


class KnowledgeBatchCreator(Protocol):
    def find_source_id(self, title: str) -> str | None:
        """タイトルが一致する資料の ID を返す。"""
        ...

    def find_note_id(self, title: str) -> str | None:
        """タイトルが一致するノートの ID を返す。"""
        ...

    def find_existing_source_ids(self, ids: Collection[str]) -> set[str]:
        """ids のうち、登録されている資料の ID を返す。"""
        ...

    def find_existing_note_ids(self, ids: Collection[str]) -> set[str]:
        """ids のうち、登録されているノートの ID を返す。"""
        ...

    def add_batch(self, sources: Sequence[Source], notes: Sequence[Note]) -> None:
        """資料とノートをまとめて追加する。失敗した場合は何も追加しない。"""
        ...
