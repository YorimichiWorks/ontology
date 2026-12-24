from typing import Protocol


class RevisionFailed(Exception):
    pass


class Reviser(Protocol):
    async def revise(self, text: str, instruction: str) -> str: ...
