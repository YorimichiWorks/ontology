from collections.abc import Sequence
from dataclasses import dataclass

from domain.transcription.entities.page_text import PageText
from domain.transcription.errors import TooManyPages
from domain.transcription.limits import MAX_PAGES
from domain.transcription.utils.format_text import format_pages


@dataclass(frozen=True)
class Transcript:
    """ページ順に連結して整形した本文と、認識に失敗したページの位置(1 始まり)。"""

    text: str
    failed_pages: tuple[int, ...]

    @classmethod
    def from_pages(cls, pages: Sequence[PageText]) -> "Transcript":
        if len(pages) > MAX_PAGES:
            raise TooManyPages(f"At most {MAX_PAGES} pages can be combined")
        failed_pages = tuple(number for number, page in enumerate(pages, start=1) if page.failed)
        return cls(text=format_pages(pages), failed_pages=failed_pages)
