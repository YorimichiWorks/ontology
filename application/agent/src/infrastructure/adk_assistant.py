import asyncio
from collections import defaultdict
from contextlib import aclosing

from google.adk.agents.run_config import RunConfig
from google.adk.runners import Runner
from google.genai import types


class AdkAssistant:
    def __init__(self, runner: Runner) -> None:
        self.runner = runner
        self.locks = defaultdict(asyncio.Lock)

    async def answer(self, user_id: str, text: str) -> str:
        if text == "リセット":
            async with self.locks[user_id]:
                await self.runner.session_service.delete_session(
                    app_name=self.runner.app_name, user_id=user_id, session_id=user_id
                )
            return "会話をリセットしました。"
        events = self.runner.run_async(
            user_id=user_id,
            session_id=user_id,
            new_message=types.Content(role="user", parts=[types.Part(text=text)]),
            run_config=RunConfig(max_llm_calls=6),
        )
        async with self.locks[user_id], aclosing(events):
            async for event in events:
                if event.is_final_response() and event.content and not event.error_code:
                    answer = "".join(
                        part.text
                        for part in event.content.parts or []
                        if part.text and not part.thought
                    ).strip()
                    if answer:
                        return answer
        raise RuntimeError("No final answer")
