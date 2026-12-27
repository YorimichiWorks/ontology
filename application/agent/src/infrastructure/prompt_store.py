import asyncio
import hashlib
import logging
import time
from collections.abc import Awaitable, Callable

from cachetools import TTLCache
from google.adk.agents.readonly_context import ReadonlyContext

from core.config import get_settings

logger = logging.getLogger(__name__)

TTL_SECONDS = 30
TIMEOUT_SECONDS = 2
# 初回は認証情報の探索に時間がかかることがあり、打ち切ると毎回やり直しになる。
FIRST_TIMEOUT_SECONDS = 30


def prompt_fetcher() -> Callable[[], Awaitable[str]]:
    """Prompt Management からシステム指示の本文を読む関数を返す。"""
    client = None

    async def fetch() -> str:
        nonlocal client
        settings = get_settings()
        prompt_id = settings.require("agent_prompt_id")
        if client is None:
            import agentplatform

            client = agentplatform.Client(
                project=settings.require("runtime_project"),
                location=settings.require("runtime_location"),
            )
        prompt = await client.aio.prompts.get(prompt_id=prompt_id)
        data = prompt.prompt_data
        instruction = data.system_instruction if data else None
        parts = (instruction.parts if instruction else None) or []
        return "".join(part.text or "" for part in parts).strip()

    return fetch


class PromptStore:
    """指示をキャッシュして返す、ADK の InstructionProvider。"""

    def __init__(
        self,
        fetch: Callable[[], Awaitable[str]],
        clock: Callable[[], float] = time.monotonic,
        timeout: float = TIMEOUT_SECONDS,
        first_timeout: float = FIRST_TIMEOUT_SECONDS,
    ) -> None:
        self.fetch = fetch
        self.clock = clock
        self.timeout = timeout
        self.first_timeout = first_timeout
        self.lock = asyncio.Lock()
        self.text: str | None = None
        self.expires = 0.0
        # 1回の回答の中で指示が変わらないように、呼び出しごとに保持する。
        self.pinned: TTLCache[str, str] = TTLCache(maxsize=1000, ttl=600)

    async def __call__(self, context: ReadonlyContext) -> str:
        text = self.pinned.get(context.invocation_id)
        if text is None:
            text = await self._latest()
            self.pinned[context.invocation_id] = text
        return text

    async def _latest(self) -> str:
        async with self.lock:
            if self.text is not None and self.clock() < self.expires:
                return self.text
            timeout = self.first_timeout if self.text is None else self.timeout
            try:
                text = await asyncio.wait_for(self.fetch(), timeout)
                if not text:
                    raise ValueError("Empty system instruction")
            except Exception:
                logger.warning("Failed to fetch the prompt", exc_info=True)
                if self.text is None:
                    raise
            else:
                if text != self.text:
                    digest = hashlib.sha256(text.encode()).hexdigest()[:12]
                    # 既定のログ設定でも残るように warning で出す。
                    logger.warning("Prompt changed: sha256=%s", digest)
                self.text = text
            self.expires = self.clock() + TTL_SECONDS
            return self.text
