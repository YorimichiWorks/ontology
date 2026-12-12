from dataclasses import dataclass


@dataclass(frozen=True)
class Section:
    """見出し 1 つ分の本文。最初の見出しより前の本文は、見出しを持たない。"""

    heading: str | None
    body: str
