from dataclasses import dataclass

from domain.transcription.errors import InvalidPage


@dataclass(frozen=True)
class PageText:
    """1 ページ分の本文。失敗したページの本文は空である。"""

    text: str
    failed: bool = False

    def __post_init__(self) -> None:
        if self.failed and self.text:
            raise InvalidPage("A failed page must not have text")
