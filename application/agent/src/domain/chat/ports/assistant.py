from typing import Protocol


class Assistant(Protocol):
    async def answer(self, user_id: str, text: str) -> str: ...
