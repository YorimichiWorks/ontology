from dataclasses import dataclass


@dataclass(frozen=True)
class TagCount:
    name: str
    note_count: int
