from typing import Any

from google.adk.runners import Runner
from google.adk.sessions import Session, VertexAiSessionService

from agents.knowledge.agent import root_agent
from core.config import get_settings
from infrastructure.adk_assistant import AdkAssistant


class ManagedSessions(VertexAiSessionService):
    async def create_session(self, **kwargs: Any) -> Session:
        return await super().create_session(**kwargs, ttl="86400s")


class KnowledgeRuntime:
    def __init__(self) -> None:
        settings = get_settings()
        sessions = ManagedSessions(
            project=settings.require("runtime_project"),
            location=settings.require("runtime_location"),
            agent_engine_id=settings.require("google_cloud_agent_engine_id"),
        )
        self.assistant = AdkAssistant(
            Runner(
                app_name="knowledge",
                agent=root_agent,
                session_service=sessions,
                auto_create_session=True,
            )
        )

    async def async_query(self, user_id: str, text: str) -> dict[str, str]:
        return {"answer": await self.assistant.answer(user_id, text)}


app = KnowledgeRuntime()
