from collections.abc import Sequence

from domain.transcription.entities.page_text import PageText
from domain.transcription.entities.transcript import Transcript
from domain.transcription.entities.transcript_format import TranscriptFormat


def format_transcript(
    pages: Sequence[PageText],
    output_format: TranscriptFormat = TranscriptFormat.TEXT,
) -> Transcript:
    """利用者が決めた順序のページを連結し、指定した形式に整形して返す。"""
    return Transcript.from_pages(pages, output_format)
