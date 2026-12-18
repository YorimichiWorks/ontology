from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from core.config import get_settings
from domain.chat.ports.assistant import Assistant
from domain.chat.use_cases.reply import Reply
from infrastructure.line_messenger import LineMessenger
from presentation.webhook import webhook


@asynccontextmanager
async def create_assistant(secret: str) -> AsyncIterator[Assistant]:
    settings = get_settings()
    if settings.agent_engine_name:
        import agentplatform

        from infrastructure.runtime_assistant import RuntimeAssistant

        name = settings.require("agent_engine_name")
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
    settings = get_settings()
    user_ids = settings.require("line_allowed_user_ids").split(",")
    allowed = {v.strip() for v in user_ids if v.strip()}
    group_ids = settings.line_allowed_group_ids
    raw_groups = group_ids.get_secret_value() if group_ids else ""
    groups = {v.strip() for v in raw_groups.split(",") if v.strip()}
    if not allowed:
        raise ValueError("Empty LINE allowlist")
    secret = settings.require("line_channel_secret")
    messenger = LineMessenger(settings.require("line_channel_access_token"))

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with create_assistant(secret) as assistant:
            app.include_router(
                webhook(secret, allowed, Reply(assistant, messenger), groups)
            )
            yield

    return FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
