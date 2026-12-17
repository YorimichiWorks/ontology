from typing import Protocol


class Messenger(Protocol):
    async def reply(self, token: str, text: str) -> None: ...
