import asyncio
from collections.abc import Sequence
from contextlib import suppress

from domain.transcription.entities.page_text import PageText
from domain.transcription.entities.transcript import Transcript
from domain.transcription.entities.transcript_format import TranscriptFormat
from domain.transcription.errors import ArchiveFailed
from domain.transcription.ports.transcript_archive import TranscriptArchive


class FormatTranscript:
    """利用者が決めた順序のページを連結し、指定した形式に整形して返す。

    archive を渡すと、整形した本文を保存する。保存の失敗は整形の失敗にしない。
    """

    def __init__(self, archive: TranscriptArchive | None = None) -> None:
        self._archive = archive

    async def execute(
        self,
        pages: Sequence[PageText],
        output_format: TranscriptFormat = TranscriptFormat.TEXT,
    ) -> Transcript:
        # 16 MiB の整形は CPU を使うため、イベントループを止めない。
        transcript = await asyncio.to_thread(Transcript.from_pages, pages, output_format)
        if self._archive is not None:
            with suppress(ArchiveFailed):
                await self._archive.save(transcript.text, output_format)
        return transcript
