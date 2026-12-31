import asyncio
from dataclasses import dataclass

from domain.markdown_conversion.ports.chapter_classifier import ChapterClassifier
from domain.markdown_conversion.utils.candidates import MAX_LINES, extract
from domain.markdown_conversion.utils.markdown import ChapterHeading, render, validate
from domain.transcription.entities.transcript_format import TranscriptFormat
from domain.transcription.errors import ArchiveFailed
from domain.transcription.ports.transcript_archive import TranscriptArchive


@dataclass(frozen=True)
class ConversionResult:
    markdown: str | None
    chapters: list[ChapterHeading]
    warnings: list[str]
    archived: bool
    candidate_count: int
    llm_calls: int


class ConvertBookToMarkdown:
    def __init__(self, classifier: ChapterClassifier, archive: TranscriptArchive | None):
        self._classifier = classifier
        self._archive = archive

    async def execute(self, text: str) -> ConversionResult:
        if text.count("\n") + text.count("\r") - text.count("\r\n") > MAX_LINES:
            return ConversionResult(None, [], ["行数が20万行を超えています。"], False, 0, 0)
        lines = text.splitlines(keepends=True)
        candidates, reason = await asyncio.to_thread(extract, lines)
        if reason:
            return ConversionResult(None, [], [reason], False, len(candidates), 0)
        result = await self._classifier.classify(candidates)
        chapters, warnings = validate(lines, candidates, result)
        if not chapters:
            return ConversionResult(None, [], warnings, False, len(candidates), result.calls)
        markdown = await asyncio.to_thread(render, lines, chapters)
        archived = False
        if self._archive is None:
            warnings.append("Cloud Storageの保存先が設定されていません。")
        else:
            try:
                await self._archive.save(markdown, TranscriptFormat.MARKDOWN)
                archived = True
            except ArchiveFailed:
                warnings.append("Cloud Storageへの保存に失敗しました。ダウンロードしてください。")
        return ConversionResult(
            markdown, chapters, warnings, archived, len(candidates), result.calls
        )
