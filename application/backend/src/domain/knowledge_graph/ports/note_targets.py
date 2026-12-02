from collections.abc import Collection
from typing import Protocol


class NoteTargetFinder(Protocol):
    def find_existing_source_ids(self, ids: Collection[str]) -> set[str]:
        """ids のうち、登録されている資料の ID を返す。"""
        ...

    def find_existing_note_ids(self, ids: Collection[str]) -> set[str]:
        """ids のうち、登録されているノートの ID を返す。"""
        ...
