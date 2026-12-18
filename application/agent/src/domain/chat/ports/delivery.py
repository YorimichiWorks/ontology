from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Job:
    key: str
    user: str
    text: str
    token: str
    deadline: float


class Queue(Protocol):
    async def enqueue(self, job: Job) -> None: ...


class Record(Protocol):
    async def read(self) -> dict: ...
    async def write(self, state: dict) -> None:
        """読み取った世代から更新されていれば例外にする。"""
        ...
