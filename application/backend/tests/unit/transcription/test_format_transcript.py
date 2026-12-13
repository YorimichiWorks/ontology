import asyncio

from domain.transcription.entities.page_text import PageText
from domain.transcription.entities.transcript_format import TranscriptFormat
from domain.transcription.errors import ArchiveFailed
from domain.transcription.use_cases.format_transcript import FormatTranscript


class FakeArchive:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.saved: list[tuple[str, TranscriptFormat]] = []

    async def save(self, text: str, output_format: TranscriptFormat) -> None:
        self.saved.append((text, output_format))
        if self.error is not None:
            raise self.error


def _execute(use_case: FormatTranscript):
    pages = [PageText("第一章\n")]
    return asyncio.run(use_case.execute(pages, TranscriptFormat.MARKDOWN))


def test_archives_returned_text():
    archive = FakeArchive()

    transcript = _execute(FormatTranscript(archive))

    assert archive.saved == [(transcript.text, TranscriptFormat.MARKDOWN)]


def test_archive_failure_does_not_fail_formatting():
    transcript = _execute(FormatTranscript(FakeArchive(ArchiveFailed("x"))))

    assert "第一章" in transcript.text


def test_formats_without_archive():
    assert "第一章" in _execute(FormatTranscript()).text
