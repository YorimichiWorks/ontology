from dataclasses import dataclass, field


@dataclass(frozen=True)
class Note:
    path: str
    title: str
    body: str
    tags: tuple[str, ...] = field(default_factory=tuple)
