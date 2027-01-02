from typing import Protocol

from domain.markdown_conversion.entities.chapter_candidate import ChapterCandidate
from domain.markdown_conversion.entities.classification_result import ClassificationResult


class ClassificationFailed(Exception):
    pass


class ChapterClassifier(Protocol):
    async def classify(self, candidates: list[ChapterCandidate]) -> ClassificationResult: ...
