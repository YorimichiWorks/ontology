from fastmcp import FastMCP
from starlette.testclient import TestClient

from core.config import Settings
from main import build_http_middleware
from presentation.http.paths import TRANSCRIPTIONS_PATH

_ORIGIN = "https://app.example.com"


def _client(frontend_origin: str | None) -> TestClient:
    settings = Settings(_env_file=None, frontend_origin=frontend_origin)
    app = FastMCP("test").http_app(
        path=settings.mcp_path,
        stateless_http=True,
        middleware=build_http_middleware(settings, auth_enabled=False),
    )
    return TestClient(app, base_url="http://localhost:8000")


def _preflight(client: TestClient, origin: str):
    return client.options(
        TRANSCRIPTIONS_PATH,
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization",
        },
    )


def test_allows_preflight_from_frontend_origin_without_authorization():
    with _client(_ORIGIN) as client:
        response = _preflight(client, _ORIGIN)

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == _ORIGIN
    assert "POST" in response.headers["access-control-allow-methods"]
    assert "authorization" in response.headers["access-control-allow-headers"].lower()
    assert "access-control-allow-credentials" not in response.headers


def test_rejects_preflight_from_other_origin():
    with _client(_ORIGIN) as client:
        response = _preflight(client, "https://evil.example.com")

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_exposes_retry_after_on_actual_request():
    with _client(_ORIGIN) as client:
        response = client.post(TRANSCRIPTIONS_PATH, headers={"Origin": _ORIGIN})

    assert response.headers["access-control-allow-origin"] == _ORIGIN
    assert "Retry-After" in response.headers["access-control-expose-headers"]


def test_does_not_enable_cors_without_frontend_origin():
    with _client(None) as client:
        response = _preflight(client, _ORIGIN)

    assert "access-control-allow-origin" not in response.headers
