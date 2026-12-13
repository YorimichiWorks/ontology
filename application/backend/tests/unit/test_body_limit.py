import pytest
from fastmcp import FastMCP
from fastmcp.server.auth.providers.google import GoogleProvider
from key_value.aio.stores.memory import MemoryStore
from starlette.testclient import TestClient

from core.config import Settings
from main import build_http_middleware
from presentation.http.paths import TRANSCRIPT_FORMAT_PATH, TRANSCRIPTIONS_PATH

_MCP_LIMIT = 2048
_OTHER_LIMIT = 1024
_TRANSCRIPTION_LIMIT = 4096
_FORMAT_LIMIT = 8192
_OAUTH_PATHS = ["/register", "/authorize", "/token", "/consent"]


def _client(auth_enabled: bool) -> TestClient:
    auth = None
    if auth_enabled:
        auth = GoogleProvider(
            client_id="test.apps.googleusercontent.com",
            client_secret="secret",
            base_url="http://localhost:8000",
            required_scopes=["openid", "email"],
            jwt_signing_key="k" * 40,
            client_storage=MemoryStore(),
        )
    settings = Settings(
        _env_file=None,
        auth_rate_limit_per_minute=1000,
        mcp_max_body_bytes=_MCP_LIMIT,
        http_max_body_bytes=_OTHER_LIMIT,
        transcription_max_body_bytes=_TRANSCRIPTION_LIMIT,
        transcript_format_max_body_bytes=_FORMAT_LIMIT,
    )
    app = FastMCP("test", auth=auth).http_app(
        path=settings.mcp_path,
        stateless_http=True,
        middleware=build_http_middleware(settings, auth_enabled),
    )
    return TestClient(app, base_url="http://localhost:8000")


def _post(client: TestClient, path: str, content):
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    return client.post(path, content=content, headers=headers)


@pytest.mark.parametrize("path", _OAUTH_PATHS)
def test_rejects_oversized_oauth_request(path):
    with _client(auth_enabled=True) as client:
        response = _post(client, path, b"a" * (_OTHER_LIMIT + 1))

    assert response.status_code == 413


@pytest.mark.parametrize("path", _OAUTH_PATHS)
def test_passes_oauth_request_within_limit(path):
    with _client(auth_enabled=True) as client:
        response = _post(client, path, b"a" * _OTHER_LIMIT)

    assert response.status_code != 413


def test_rejects_oversized_request_without_content_length():
    chunks = (b"a" * _OTHER_LIMIT for _ in range(2))

    with _client(auth_enabled=True) as client:
        response = _post(client, "/register", chunks)

    assert response.status_code == 413


@pytest.mark.parametrize(("size", "rejected"), [(_MCP_LIMIT, False), (_MCP_LIMIT + 1, True)])
def test_limits_mcp_request(size, rejected):
    with _client(auth_enabled=False) as client:
        response = _post(client, "/mcp", b"a" * size)

    assert (response.status_code == 413) is rejected


@pytest.mark.parametrize(
    ("path", "limit"),
    [(TRANSCRIPTIONS_PATH, _TRANSCRIPTION_LIMIT), (TRANSCRIPT_FORMAT_PATH, _FORMAT_LIMIT)],
)
@pytest.mark.parametrize("offset", [0, 1])
def test_limits_rest_request_per_path(path, limit, offset):
    with _client(auth_enabled=False) as client:
        response = _post(client, path, b"a" * (limit + offset))

    assert (response.status_code == 413) is bool(offset)


def test_rest_request_without_content_length_is_cut_off():
    chunks = (b"a" * _TRANSCRIPTION_LIMIT for _ in range(2))

    with _client(auth_enabled=False) as client:
        response = _post(client, TRANSCRIPTIONS_PATH, chunks)

    assert response.status_code == 413


def test_default_limits():
    settings = Settings(_env_file=None)

    assert settings.mcp_max_body_bytes == 1024 * 1024
    assert settings.http_max_body_bytes == 64 * 1024
    assert settings.transcription_max_body_bytes == 6 * 1024 * 1024
    assert settings.transcript_format_max_body_bytes == 16 * 1024 * 1024
