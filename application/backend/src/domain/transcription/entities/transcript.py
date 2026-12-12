from collections.abc import Sequence
from dataclasses import dataclass

from domain.transcription.entities.page_text import PageText
from domain.transcription.entities.section import Section
from domain.transcription.entities.transcript_format import TranscriptFormat
from domain.transcription.errors import TooManyPages
from domain.transcription.limits import MAX_PAGES
from domain.transcription.utils.format_text import (
    build_paragraphs,
    render_markdown,
    render_text,
    split_sections,
)


@dataclass(frozen=True)
class Transcript:
    """ページ順に連結して整形した本文。

    text は指定した形式の全文、sections は見出しごとの本文(エスケープしない)、
    failed_pages は認識に失敗したページの位置(1 始まり)。
    """

    text: str
    sections: tuple[Section, ...]
    failed_pages: tuple[int, ...]

    @classmethod
    def from_pages(
        cls,
        pages: Sequence[PageText],
        output_format: TranscriptFormat = TranscriptFormat.TEXT,
    ) -> "Transcript":
        if len(pages) > MAX_PAGES:
            raise TooManyPages(f"At most {MAX_PAGES} pages can be combined")
        failed_pages = tuple(number for number, page in enumerate(pages, start=1) if page.failed)
        paragraphs = build_paragraphs(pages)
        render = render_markdown if output_format is TranscriptFormat.MARKDOWN else render_text
        return cls(
            text=render(paragraphs),
            sections=split_sections(paragraphs),
            failed_pages=failed_pages,
        )
