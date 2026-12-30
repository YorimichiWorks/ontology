import json
import time
from types import SimpleNamespace

import pytest
import structlog
from cryptography.fernet import Fernet
from fastapi import FastAPI
from fastmcp.server.auth import MultiAuth
from google.auth.exceptions import TransportError
from key_value.aio.stores.memory import MemoryStore
from starlette.testclient import TestClient
from test_mcp_server import _container

from core.auth import build_auth
from core.config import Settings
from presentation.mcp.access import allow_emails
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
    monkeypatch.setenv("FASTAPI_PUBLIC_URL", _BASE_URL)
    monkeypatch.setattr("core.auth.build_firestore_store", lambda _: MemoryStore())

    def verify(token, request, audience):
        if audience != _BASE_URL or "@" not in token:
            raise ValueError("invalid token")
        return {"email": token, "email_verified": True, "exp": int(time.time()) + 3600, "sub": "1"}

    monkeypatch.setattr("google.oauth2.id_token.verify_oauth2_token", verify)


def _rpc(token: str, method: str, params: dict, settings: Settings | None = None):
    settings = settings or _settings()
    app = FastAPI()
    create_mcp_server(
        app,
        _container(),
        auth=build_auth(settings),
        allowed_emails=settings.auth_allowed_emails,
        service_account_emails=settings.auth_service_account_emails,
    )

    with TestClient(app, base_url=_BASE_URL) as client:
        return client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/json, text/event-stream",
            },
        )


def _result(response):
    data = next(line for line in response.text.splitlines() if line.startswith("data: "))
    return json.loads(data.removeprefix("data: "))["result"]


def test_service_account_lists_only_read_tools():
    response = _rpc(_AGENT, "tools/list", {})

    assert response.status_code == 200
    assert {tool["name"] for tool in _result(response)["tools"]} == _READ_TOOLS


def test_service_account_can_call_read_tool():
    response = _rpc(_AGENT, "tools/call", {"name": "list_tags", "arguments": {}})

    assert _result(response)["isError"] is False


def test_service_account_is_denied_tools_outside_allow_list():
    check = allow_emails([], [_AGENT])
    token = SimpleNamespace(claims={"email": _AGENT, "email_verified": True})
    context = SimpleNamespace(token=token, component=SimpleNamespace(name="other_tool"))

    assert check(context) is False


def test_service_account_stays_read_only_when_listed_as_user():
    settings = _settings(auth_allowed_emails=[_AGENT])

    response = _rpc(_AGENT, "tools/list", {}, settings)

    assert {tool["name"] for tool in _result(response)["tools"]} == _READ_TOOLS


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


def test_oauth_discovery_through_fastapi():
    app = FastAPI()
    create_mcp_server(app, _container(), auth=build_auth(_settings()))
    with TestClient(app, base_url=_BASE_URL) as client:
        response = client.get("/.well-known/oauth-authorization-server")
        assert response.status_code == 200
        metadata = response.json()
        assert metadata["token_endpoint"] == f"{_BASE_URL}/token"
        assert metadata["authorization_endpoint"] == f"{_BASE_URL}/authorize"
        assert metadata["registration_endpoint"] == f"{_BASE_URL}/register"
        challenge = client.post("/mcp")
        assert challenge.status_code == 401
        assert "resource_metadata" in challenge.headers["www-authenticate"]
