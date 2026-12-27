import asyncio
import base64
import hmac
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from google.adk.agents import Agent
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from pydantic_settings import SettingsError

from core.config import get_settings, mcp_connection
from domain.chat.use_cases.reply import Reply
from infrastructure.adk_assistant import AdkAssistant
from infrastructure.line_messenger import LineMessenger
from presentation.webhook import webhook


@pytest.fixture(autouse=True)
def clear_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_CONFIG", raising=False)
    get_settings.cache_clear()


def test_webhook() -> None:
    assistant, messenger = AsyncMock(), AsyncMock()
    assistant.answer.return_value = "回答"
    app = FastAPI()
    app.include_router(webhook("secret", {"u"}, Reply(assistant, messenger)))
    event = {
        "type": "message",
        "source": {"type": "user", "userId": "u"},
        "message": {"type": "text", "text": " 質問 "},
        "replyToken": "token",
        "webhookEventId": "1",
    }
    with TestClient(app) as client:

        def send(body: bytes, secret: bytes = b"secret") -> int:
            signature = base64.b64encode(hmac.digest(secret, body, "sha256")).decode()
            return client.post(
                "/api/v1/line/webhook",
                content=body,
                headers={"x-line-signature": signature},
            ).status_code

        assert send(b"bad", b"wrong") == 401
        assert send(b"bad") == 400
        assert send(b'{"events":[]}') == 200
        body = json.dumps(
            {
                "events": [
                    event | {"source": {"type": "group", "userId": "u"}},
                    event | {"source": {"type": "user", "userId": "other"}},
                    event | {"message": {"type": "image"}},
                ]
            }
        ).encode()
        assert send(body) == 200
        assistant.answer.assert_not_awaited()
        body = json.dumps({"events": [event]}).encode()
        assert send(body) == send(body) == 200
        assistant.answer.assert_awaited_once_with("u", "質問")
        messenger.reply.assert_awaited_once_with("token", "回答")


@pytest.mark.parametrize(
    ("user", "is_self", "logged"),
    [("u", True, True), ("other", True, False), ("u", False, False)],
)
def test_log_unallowed_group(
    caplog: pytest.LogCaptureFixture, user: str, is_self: bool, logged: bool
) -> None:
    assistant = AsyncMock()
    app = FastAPI()
    app.include_router(webhook("secret", {"u"}, Reply(assistant, AsyncMock())))
    mention = {"mentionees": [{"index": 0, "length": 4, "isSelf": is_self}]}
    event = {
        "type": "message",
        "source": {"type": "group", "groupId": "C123", "userId": user},
        "message": {"type": "text", "text": "@bot 秘密の質問", "mention": mention},
        "replyToken": "token",
        "webhookEventId": "1",
    }
    body = json.dumps({"events": [event]}).encode()
    signature = base64.b64encode(hmac.digest(b"secret", body, "sha256")).decode()
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/line/webhook",
            content=body,
            headers={"x-line-signature": signature},
        )
    assert response.status_code == 200
    assert ("C123" in caplog.text) is logged
    assert "秘密の質問" not in caplog.text
    assistant.answer.assert_not_awaited()


def test_fallback() -> None:
    assistant, messenger = AsyncMock(), AsyncMock()
    assistant.answer.side_effect = TimeoutError()
    asyncio.run(Reply(assistant, messenger).execute("u", "question", "token"))
    assert "回答を取得できません" in messenger.reply.await_args.args[1]


def test_line_limit() -> None:
    with patch("infrastructure.line_messenger.MessagingApi") as api:
        LineMessenger("key")._send("token", "😀" * 3000)
        request = api.return_value.reply_message.call_args.args[0]
        assert request.reply_token == "token"
        assert request.messages[0].text == "😀" * 2499 + "…"


def test_static_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MCP_URL", "https://example.org/mcp")
    monkeypatch.setenv("MCP_ACCESS_TOKEN", "abc")
    assert mcp_connection()[1]() == {"Authorization": "Bearer abc"}
    monkeypatch.setenv("MCP_URL", "http://example.org/mcp")
    get_settings.cache_clear()
    with pytest.raises(ValueError):
        mcp_connection()


def test_local_without_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MCP_URL", "http://127.0.0.1:8000/mcp")
    monkeypatch.delenv("MCP_ACCESS_TOKEN", raising=False)
    assert mcp_connection()[1]() == {}


@pytest.mark.parametrize("token", [None, "  "])
def test_remote_uses_id_token(
    monkeypatch: pytest.MonkeyPatch, token: str | None
) -> None:
    monkeypatch.setenv("MCP_URL", "https://example.org/mcp")
    monkeypatch.delenv("MCP_ACCESS_TOKEN", raising=False)
    if token:
        monkeypatch.setenv("MCP_ACCESS_TOKEN", token)
    credentials = MagicMock(valid=False, token=None)

    def refresh(request) -> None:
        credentials.token = f"token-{credentials.refresh.call_count}"
        credentials.valid = True

    credentials.refresh.side_effect = refresh
    with patch(
        "google.oauth2.id_token.fetch_id_token_credentials",
        return_value=credentials,
    ) as fetch:
        _, headers = mcp_connection()
        fetch.assert_not_called()
        assert headers() == {"Authorization": "Bearer token-1"}
        assert headers() == {"Authorization": "Bearer token-1"}
        credentials.valid = False
        assert headers() == {"Authorization": "Bearer token-2"}
    fetch.assert_called_once()
    assert fetch.call_args.args == ("https://example.org",)


class FakeModel(BaseLlm):
    async def generate_content_async(self, llm_request, stream=False):
        yield LlmResponse(
            content=types.Content(
                role="model", parts=[types.Part(text=str(len(llm_request.contents)))]
            )
        )


def test_history() -> None:
    async def run() -> None:
        async with Runner(
            app_name="knowledge",
            agent=Agent(name="knowledge", model=FakeModel(model="fake")),
            session_service=InMemorySessionService(),
            auto_create_session=True,
        ) as runner:
            assistant = AdkAssistant(runner)
            assert await assistant.answer("u", "one") == "1"
            assert await assistant.answer("u", "two") == "3"
            assert await assistant.answer("v", "one") == "1"
            assert "リセット" in await assistant.answer("u", "リセット")
            assert await assistant.answer("u", "three") == "1"
            assert await assistant.answer("v", "two") == "3"

    asyncio.run(run())


def test_app_and_read_only_tools(monkeypatch: pytest.MonkeyPatch) -> None:
    from google.adk.tools.mcp_tool.mcp_session_manager import MCPSessionManager
    from mcp.types import ListToolsResult, Tool

    monkeypatch.setenv("MCP_URL", "http://127.0.0.1:8000/mcp")
    monkeypatch.setenv("LINE_CHANNEL_SECRET", "test")
    monkeypatch.setenv("LINE_CHANNEL_ACCESS_TOKEN", "token")
    monkeypatch.setenv("LINE_ALLOWED_USER_IDS", "u")
    from agents.knowledge.agent import root_agent
    from main import create_app

    names = [
        "search_graph",
        "list_tags",
        "list_notes",
        "list_sources",
        "add_note",
        "delete_note",
    ]
    with patch.object(MCPSessionManager, "create_session") as create:
        create.return_value.list_tools.return_value = ListToolsResult(
            tools=[
                Tool(name=name, inputSchema={"type": "object", "properties": {}})
                for name in names
            ]
        )
        context = MagicMock()
        tools = asyncio.run(root_agent.tools[0].get_tools(context))
        assert [tool.name for tool in tools] == names[:4]
    with TestClient(create_app()) as client:
        body = b'{"events":[]}'
        signature = base64.b64encode(hmac.digest(b"test", body, "sha256")).decode()
        assert (
            client.post(
                "/api/v1/line/webhook",
                content=body,
                headers={"X-Line-Signature": signature},
            ).status_code
            == 200
        )


def test_remote_assistant(monkeypatch: pytest.MonkeyPatch) -> None:
    from main import create_assistant

    name = "projects/123/locations/asia-northeast1/reasoningEngines/456"
    monkeypatch.setenv("AGENT_ENGINE_NAME", name)
    monkeypatch.setenv("MCP_URL", "https://example.org/mcp")
    monkeypatch.delenv("MCP_ACCESS_TOKEN", raising=False)

    async def run() -> None:
        with patch("agentplatform.Client") as client:
            get = client.return_value.agent_engines.get
            query = AsyncMock(return_value={"answer": "回答"})
            get.return_value.async_query = query
            async with create_assistant("secret") as assistant:
                get.assert_called_once_with(name=name)
                for user in ["alice", "alice", "bob"]:
                    assert await assistant.answer(user, "質問") == "回答"
                ids = [call.kwargs["user_id"] for call in query.await_args_list]
                assert ids[0] == ids[1] != ids[2]
                assert ids[0].startswith("line-") and "alice" not in ids[0]
                query.return_value = {"answer": ""}
                with pytest.raises(RuntimeError):
                    await assistant.answer("alice", "質問")

    asyncio.run(run())


def test_managed_session(monkeypatch: pytest.MonkeyPatch) -> None:
    from google.adk.sessions import VertexAiSessionService

    monkeypatch.setenv("RUNTIME_PROJECT", "test")
    monkeypatch.setenv("RUNTIME_LOCATION", "asia-northeast1")
    monkeypatch.setenv("GOOGLE_CLOUD_AGENT_ENGINE_ID", "123")
    monkeypatch.setenv("MCP_URL", "http://localhost/mcp")
    from runtime import app

    async def run() -> None:
        sessions = app.assistant.runner.session_service
        with patch.object(VertexAiSessionService, "create_session") as create:
            await sessions.create_session(
                app_name="knowledge", user_id="line-abc", session_id="line-abc"
            )
            create.assert_awaited_once_with(
                app_name="knowledge",
                user_id="line-abc",
                session_id="line-abc",
                ttl="86400s",
            )
        with patch.object(app.assistant, "answer", return_value="回答") as answer:
            assert await app.async_query("line-abc", "質問") == {"answer": "回答"}
            answer.assert_awaited_once_with("line-abc", "質問")

    asyncio.run(run())


@pytest.mark.parametrize(
    "value",
    [
        "not json",
        '{"temperature": 3}',
        '{"thinking_level": "max"}',
        '{"thinkinglevel": "low"}',
        '{"model": " "}',
        '{"location": ""}',
    ],
)
def test_invalid_gemini_config(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("GEMINI_CONFIG", value)
    with pytest.raises((ValueError, SettingsError)):
        get_settings()


@pytest.mark.parametrize(
    ("value", "model", "temperature", "level"),
    [
        (None, "gemini-2.5-flash", None, None),
        (
            '{"model": "gemini-test", "temperature": 0.2, "thinking_level": "low"}',
            "gemini-test",
            0.2,
            types.ThinkingLevel.LOW,
        ),
    ],
)
def test_gemini_request(
    monkeypatch: pytest.MonkeyPatch,
    value: str | None,
    model: str,
    temperature: float | None,
    level: types.ThinkingLevel | None,
) -> None:
    monkeypatch.setenv("MCP_URL", "http://127.0.0.1:8000/mcp")
    if value:
        monkeypatch.setenv("GEMINI_CONFIG", value)
    from agents.knowledge.agent import create_agent

    agent = create_agent()
    assert agent.model == model
    requests = []

    class RecordingModel(FakeModel):
        async def generate_content_async(self, llm_request, stream=False):
            requests.append(llm_request)
            async for response in super().generate_content_async(llm_request):
                yield response

    async def run() -> None:
        async with Runner(
            app_name="knowledge",
            agent=agent.clone(
                update={"model": RecordingModel(model="fake"), "tools": []}
            ),
            session_service=InMemorySessionService(),
            auto_create_session=True,
        ) as runner:
            await AdkAssistant(runner).answer("u", "one")

    asyncio.run(run())
    config = requests[0].config
    assert config.temperature == temperature
    thinking = config.thinking_config
    assert (thinking.thinking_level if thinking else None) == level


def test_gemini_location(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MCP_URL", "http://127.0.0.1:8000/mcp")
    monkeypatch.setenv("GEMINI_CONFIG", '{"model": "m", "location": "global"}')
    from agents.knowledge.agent import create_agent

    model = create_agent().model
    assert model.model == "m"
    with patch("agents.knowledge.agent.Client") as client:
        assert model.api_client is client.return_value
    assert client.call_args.kwargs["vertexai"] is True
    assert client.call_args.kwargs["location"] == "global"


def test_group_mentions() -> None:
    assistant, messenger = AsyncMock(), AsyncMock()
    assistant.answer.return_value = "回答"
    app = FastAPI()
    app.include_router(
        webhook("secret", {"u", "v"}, Reply(assistant, messenger), {"g", "h"})
    )

    def event(key, group="g", user="u", mentions=None, text="😀 @Bot 質問"):
        return {
            "type": "message",
            "source": {"type": "group", "groupId": group, "userId": user},
            "message": {
                "type": "text",
                "text": text,
                "mention": {"mentionees": mentions},
            },
            "replyToken": key,
            "webhookEventId": key,
        }

    bot = {"isSelf": True, "index": 3, "length": 4}
    events = [
        event("ordinary"),
        event("other", mentions=[bot | {"isSelf": False}]),
        event("blocked", "x", mentions=[bot]),
        event("unknown", user="x", mentions=[bot]),
        event("empty", mentions=[bot | {"index": 0}], text="@Bot"),
        event("bad", mentions=[bot | {"index": 1}]),
        event("first", mentions=[bot]),
        event("first", mentions=[bot]),
        event("second", "h", mentions=[bot]),
        event("third", user="v", mentions=[bot]),
    ]
    body = json.dumps({"events": events}).encode()
    signature = base64.b64encode(hmac.digest(b"secret", body, "sha256")).decode()
    with TestClient(app) as client:
        assert (
            client.post(
                "/api/v1/line/webhook",
                content=body,
                headers={"x-line-signature": signature},
            ).status_code
            == 200
        )
    assert assistant.answer.await_count == 3
    for identity in ("group_g_u", "group_h_u", "group_g_v"):
        assistant.answer.assert_any_await(identity, "😀  質問")
    assert messenger.reply.await_count == 3
    messenger.reply.assert_any_await("first", "回答")
