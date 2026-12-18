import asyncio
import logging
from typing import Literal

from domain.chat.ports.assistant import Assistant
from domain.chat.ports.messenger import Messenger, ReplyRejected

logger = logging.getLogger(__name__)


class Reply:
    def __init__(self, assistant: Assistant, messenger: Messenger) -> None:
        self.assistant = assistant
        self.messenger = messenger

    async def execute(self, user_id: str, text: str, token: str) -> None:
        await self.send(token, await self.generate(user_id, text))

    async def generate(self, user_id: str, text: str, timeout: float = 40) -> str:
        try:
            async with asyncio.timeout(timeout):
                return await self.assistant.answer(user_id, text)
        except Exception as exc:  # noqa: BLE001 -- SDK の例外は本文を記録せずここで処理
            logger.warning("Answer failed (%s)", type(exc).__name__)
            return "回答を取得できませんでした。少し待ってからもう一度お試しください。"

    async def send(
        self, token: str, answer: str
    ) -> Literal["success", "retry", "rejected"]:
        try:
            await self.messenger.reply(token, answer)
            return "success"
        except ReplyRejected:
            logger.error("LINE reply rejected")
            return "rejected"
        except Exception as exc:  # noqa: BLE001 -- SDK の例外は本文を記録せずここで処理
            logger.error("LINE reply failed (%s)", type(exc).__name__)
            return "retry"
