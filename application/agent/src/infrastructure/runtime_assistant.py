import asyncio
import hmac
from collections import defaultdict

from agentplatform import types


class RuntimeAssistant:
    def __init__(self, engine: types.AgentEngine, secret: str) -> None:
        self.engine = engine
        self.secret = secret.encode()
        self.locks = defaultdict(asyncio.Lock)

    async def answer(self, user_id: str, text: str) -> str:
        digest = hmac.digest(self.secret, b"session:" + user_id.encode(), "sha256")
        identity = "line-" + digest.hex()[:48]
        async with self.locks[identity]:
            result = await self.engine.async_query(user_id=identity, text=text)
        answer = result.get("answer")
        if not isinstance(answer, str) or not answer.strip():
            raise RuntimeError("No runtime answer")
        return answer
