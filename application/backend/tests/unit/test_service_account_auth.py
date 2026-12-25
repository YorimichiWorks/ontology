import time

import pytest
import structlog
from cryptography.fernet import Fernet
from fastmcp.server.auth import MultiAuth
from google.auth.exceptions import TransportError
from key_value.aio.stores.memory import MemoryStore
from starlette.testclient import TestClient
from test_mcp_server import _container

from core.auth import build_auth
from core.config import Settings
from presentation.mcp.server import create_mcp_server

_AGENT = "agent@project.iam.gserviceaccount.com"
_BASE_URL = "https://backend.example.com"
_READ_TOOLS = {"search_graph", "list_tags", "list_notes", "list_sources"}


def _settings(**overrides) -> Settings:
    values = {
        "google_client_id": "id",
        "google_client_secret": "secret",
        "auth_base_url": _BASE_URL,
        "auth_allowed_emails": ["me@example.com"],
        "auth_service_account_emails": [_AGENT],
        "auth_signing_key": "signing-key-for-test",
        "auth_storage_key": Fernet.generate_key().decode(),
        "firestore_database": "db",
    }
    return Settings(_env_file=None, **(values | overrides))


@pytest.fixture(autouse=True)
def fake_google(monkeypatch):
    """トークン文字列をメールアドレスとして扱い、aud が違う場合は拒否する。"""
    monkeypatch.setattr("core.auth.build_firestore_store", lambda _: MemoryStore())

    def verify(token, request, audience):
        if audience != _BASE_URL or "@" not in token:
            raise ValueError("invalid token")
        return {"email": token, "email_verified": True, "exp": int(time.time()) + 3600, "sub": "1"}

    monkeypatch.setattr("google.oauth2.id_token.verify_oauth2_token", verify)


def _rpc(token: str, method: str, params: dict, settings: Settings | None = None):
    settings = settings or _settings()
    server = create_mcp_server(
        _container(),
        auth=build_auth(settings),
        allowed_emails=settings.auth_allowed_emails,
        service_account_emails=settings.auth_service_account_emails,
    )
    app = server.http_app(path="/mcp", stateless_http=True, json_response=True)
    with TestClient(app, base_url=_BASE_URL) as client:
        return client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/json, text/event-stream",
            },
        )


def test_service_account_lists_only_read_tools():
    response = _rpc(_AGENT, "tools/list", {})

    assert response.status_code == 200
    assert {tool["name"] for tool in response.json()["result"]["tools"]} == _READ_TOOLS


def test_service_account_can_call_read_tool():
    response = _rpc(_AGENT, "tools/call", {"name": "list_tags", "arguments": {}})

    assert response.json()["result"]["isError"] is False


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("add_source", {"title": "t", "kind": "k"}),
        ("delete_note", {"id": "n"}),
        ("delete_tag", {"name": "t", "force": True}),
    ],
)
def test_service_account_cannot_call_write_tool(name, arguments):
    response = _rpc(_AGENT, "tools/call", {"name": name, "arguments": arguments})

    assert response.json()["result"]["isError"] is True


def test_service_account_stays_read_only_when_listed_as_user():
    settings = _settings(auth_allowed_emails=[_AGENT])

    response = _rpc(_AGENT, "tools/list", {}, settings)

    assert {tool["name"] for tool in response.json()["result"]["tools"]} == _READ_TOOLS


@pytest.mark.parametrize("token", ["other@project.iam.gserviceaccount.com", "broken"])
def test_rejects_other_tokens(token):
    assert _rpc(token, "tools/list", {}).status_code == 401


def test_rejects_and_logs_when_certs_are_unavailable(monkeypatch):
    def verify(token, request, audience):
        raise TransportError("connection timed out")

    monkeypatch.setattr("google.oauth2.id_token.verify_oauth2_token", verify)

    with structlog.testing.capture_logs() as logs:
        response = _rpc(_AGENT, "tools/list", {})

    assert response.status_code == 401
    assert "id_token_verification_unavailable" in [log["event"] for log in logs]


def test_keeps_oauth_endpoints():
    auth = build_auth(_settings())

    assert isinstance(auth, MultiAuth)
    paths = {route.path for route in auth.get_routes(mcp_path="/mcp")}
    assert {"/register", "/authorize", "/token", "/auth/callback"} <= paths


def test_oauth_only_without_service_accounts():
    assert not isinstance(build_auth(_settings(auth_service_account_emails=[])), MultiAuth)
