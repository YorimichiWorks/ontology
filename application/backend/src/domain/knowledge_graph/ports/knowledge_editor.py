from typing import Literal, Protocol

KnowledgeLabel = Literal["Note", "Source"]


class KnowledgeEditor(Protocol):
    def update(self, label: KnowledgeLabel, id: str, changes: dict[str, str | None]) -> None: ...

    def delete_note(self, id: str) -> None: ...

    def delete_source(self, id: str, force: bool) -> None: ...
