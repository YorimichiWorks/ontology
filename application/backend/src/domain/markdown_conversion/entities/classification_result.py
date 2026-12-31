from dataclasses import dataclass


@dataclass(frozen=True)
class Selection:
    id: int
    start_line: int
    end_line: int


@dataclass(frozen=True)
class ClassificationResult:
    chapters: list[Selection]
    excluded: list[int]
    uncertain: list[int]
    missing_chapters: list[int]
    calls: int = 1
