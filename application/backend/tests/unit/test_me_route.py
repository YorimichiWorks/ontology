import pytest
from fastapi import APIRouter
from starlette.testclient import TestClient

from core.config import Settings
from main import build_http_app
from presentation.http.auth import (
    IdTokenAuthenticator,
    IdTokenUnavailable,
    InvalidIdToken,
)
from presentation.http.me import register_me_route
from presentation.http.paths import ME_PATH

_ORIGIN = "https://app.example.com"


class _FakeVerifier:
    def verify(self, token: str) -> dict:
        if token == "invalid":
            raise InvalidIdToken("invalid")
        if token == "unavailable":
            raise IdTokenUnavailable("certs")
        return {"email": f"{token}@example.com", "email_verified": True}


def _client() -> TestClient:
    router = APIRouter()
    register_me_route(router, IdTokenAuthenticator(_FakeVerifier(), ["alice@example.com"]))
    settings = Settings(_env_file=None, frontend_origin=_ORIGIN)
    app = build_http_app(settings, False)
    app.include_router(router)
    return TestClient(app, base_url="http://localhost:8000")


def _get(token: str | None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    with _client() as client:
        return client.get(ME_PATH, headers=headers)


def test_returns_email_of_allowed_user():
    response = _get("alice")

    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.json() == {"email": "alice@example.com"}


def test_returns_403_for_unlisted_user():
    response = _get("mallory")

    assert response.status_code == 403
    assert response.json() == {"message": "このアカウントは利用できません。"}


@pytest.mark.parametrize("token", [None, "invalid"])
def test_returns_401_without_valid_token(token):
    response = _get(token)

    assert response.status_code == 401
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["www-authenticate"] == "Bearer"


def test_allows_get_preflight_from_frontend_origin():
    with _client() as client:
        response = client.options(
            ME_PATH,
            headers={
                "Origin": _ORIGIN,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization",
            },
        )

    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["access-control-allow-origin"] == _ORIGIN


def test_returns_503_when_token_cannot_be_verified():
    response = _get("unavailable")

    assert response.status_code == 503
