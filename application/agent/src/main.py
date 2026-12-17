import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from core.config import required
from domain.chat.ports.assistant import Assistant
from domain.chat.use_cases.reply import Reply
from infrastructure.line_messenger import LineMessenger
from presentation.webhook import webhook


@asynccontextmanager
async def create_assistant(secret: str) -> AsyncIterator[Assistant]:
    if os.getenv("AGENT_ENGINE_NAME"):
        import agentplatform

        from infrastructure.runtime_assistant import RuntimeAssistant

        name = required("AGENT_ENGINE_NAME")
        _, project, _, location, _, _ = name.split("/")
        client = agentplatform.Client(project=project, location=location)
        yield RuntimeAssistant(client.agent_engines.get(name=name), secret)
        return

    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService

    from agents.knowledge.agent import root_agent
    from infrastructure.adk_assistant import AdkAssistant

    async with Runner(
        app_name="knowledge",
        agent=root_agent,
        session_service=InMemorySessionService(),
        auto_create_session=True,
    ) as runner:
        yield AdkAssistant(runner)


def create_app() -> FastAPI:
    allowed = {
        v.strip() for v in required("LINE_ALLOWED_USER_IDS").split(",") if v.strip()
    }
    if not allowed:
        raise ValueError("Empty LINE allowlist")
    secret = required("LINE_CHANNEL_SECRET")
    messenger = LineMessenger(required("LINE_CHANNEL_ACCESS_TOKEN"))

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with create_assistant(secret) as assistant:
            app.include_router(webhook(secret, allowed, Reply(assistant, messenger)))
            yield

    return FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
