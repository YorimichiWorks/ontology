from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

from agents.knowledge.agent import root_agent
from core.config import required
from domain.chat.use_cases.reply import Reply
from infrastructure.adk_assistant import AdkAssistant
from infrastructure.line_messenger import LineMessenger
from presentation.webhook import webhook


def create_app() -> FastAPI:
    allowed = {
        v.strip() for v in required("LINE_ALLOWED_USER_IDS").split(",") if v.strip()
    }
    if not allowed:
        raise ValueError("Empty LINE allowlist")
    runner = Runner(
        app_name="knowledge",
        agent=root_agent,
        session_service=InMemorySessionService(),
        auto_create_session=True,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with runner:
            yield

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    reply = Reply(
        AdkAssistant(runner), LineMessenger(required("LINE_CHANNEL_ACCESS_TOKEN"))
    )
    app.include_router(webhook(required("LINE_CHANNEL_SECRET"), allowed, reply))
    return app
