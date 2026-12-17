import asyncio
import logging

from domain.chat.ports.assistant import Assistant
from domain.chat.ports.messenger import Messenger

logger = logging.getLogger(__name__)


class Reply:
    def __init__(self, assistant: Assistant, messenger: Messenger) -> None:
        self.assistant = assistant
        self.messenger = messenger

    async def execute(self, user_id: str, text: str, token: str) -> None:
        try:
            async with asyncio.timeout(40):
                answer = await self.assistant.answer(user_id, text)
        except Exception as exc:  # noqa: BLE001 -- SDK の例外は本文を記録せずここで処理
            logger.warning("Answer failed (%s)", type(exc).__name__)
            answer = (
                "回答を取得できませんでした。少し待ってからもう一度お試しください。"
            )
        try:
            await self.messenger.reply(token, answer)
        except Exception as exc:  # noqa: BLE001 -- SDK の例外は本文を記録せずここで処理
            logger.error("LINE reply failed (%s)", type(exc).__name__)
