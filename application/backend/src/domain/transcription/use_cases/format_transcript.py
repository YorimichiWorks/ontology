from collections.abc import Sequence

from domain.transcription.entities.page_text import PageText
from domain.transcription.entities.transcript import Transcript


def format_transcript(pages: Sequence[PageText]) -> Transcript:
    """利用者が決めた順序のページを連結し、整形した本文を返す。"""
    return Transcript.from_pages(pages)
