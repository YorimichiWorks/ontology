from dataclasses import dataclass


@dataclass(frozen=True)
class Line:
    line: int
    text: str
    truncated: bool = False


@dataclass(frozen=True)
class ChapterCandidate:
    id: int
    position: float
    line_number: int
    end_line: int
    chapter_number: str
    previous: list[Line]
    candidate: list[Line]
    following: list[Line]
