import pytest
from fastmcp import FastMCP
from fastmcp.server.auth.providers.google import GoogleProvider
from key_value.aio.stores.memory import MemoryStore
from starlette.testclient import TestClient

from core.config import Settings
from domain.transcription.errors import RecognitionFailed, RecognitionRateLimited
from domain.transcription.limits import MAX_IMAGE_BYTES
from domain.transcription.use_cases.transcribe_image import TranscribeImage
from main import build_http_middleware
from presentation.http.auth import Unauthorized
from presentation.http.paths import TRANSCRIPTIONS_PATH
from presentation.http.transcription import register_transcription_routes


class FakeAuthenticator:
    def __init__(self) -> None:
        self.headers: list[str | None] = []

    async def authenticate(self, authorization: str | None) -> str:
        self.headers.append(authorization)
        if authorization != "Bearer good":
            raise Unauthorized("rejected")
        return "alice@example.com"


class FakeRecognizer:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[tuple[bytes, str]] = []

    async def recognize(self, image: bytes, mime_type: str) -> str:
        self.calls.append((image, mime_type))
        if self.error is not None:
            raise self.error
        return "こんにちは"


def _client(recognizer: FakeRecognizer, oauth: bool = True) -> TestClient:
    auth = None
    if oauth:
        auth = GoogleProvider(
            client_id="test.apps.googleusercontent.com",
            client_secret="secret",
            base_url="http://localhost:8000",
            required_scopes=["openid", "email"],
            jwt_signing_key="k" * 40,
            client_storage=MemoryStore(),
        )
    server = FastMCP("test", auth=auth)
    register_transcription_routes(server, FakeAuthenticator(), TranscribeImage(recognizer))
    settings = Settings(_env_file=None, auth_rate_limit_per_minute=1000)
    app = server.http_app(
        path="/mcp", stateless_http=True, middleware=build_http_middleware(settings, oauth)
    )
    return TestClient(app, base_url="http://localhost:8000")


def _post(client, files=None, token="good", data=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return client.post(TRANSCRIPTIONS_PATH, files=files, data=data, headers=headers)


def _png(content: bytes = b"png-bytes"):
    return {"image": ("page.png", content, "image/png")}


def test_returns_text_without_mcp_oauth_token():
    recognizer = FakeRecognizer()
    with _client(recognizer) as client:
        response = _post(client, _png())

    assert response.status_code == 200
    assert response.json() == {"text": "こんにちは"}
    assert recognizer.calls == [(b"png-bytes", "image/png")]


@pytest.mark.parametrize("token", [None, "bad"])
def test_rejects_unauthenticated_request_before_recognizing(token):
    recognizer = FakeRecognizer()
    with _client(recognizer) as client:
        response = _post(client, _png(), token=token)

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert "message" in response.json()
    assert recognizer.calls == []


def test_rejects_unsupported_type():
    with _client(FakeRecognizer()) as client:
        response = _post(client, {"image": ("a.heic", b"x", "image/heic")})

    assert response.status_code == 415


def test_rejects_missing_image_field():
    with _client(FakeRecognizer()) as client:
        response = _post(client, {"other": ("a.png", b"x", "image/png")})

    assert response.status_code == 422


def test_rejects_non_multipart_request():
    with _client(FakeRecognizer()) as client:
        response = client.post(
            TRANSCRIPTIONS_PATH, json={"image": "x"}, headers={"Authorization": "Bearer good"}
        )

    assert response.status_code == 422


def test_rejects_image_given_as_plain_field():
    with _client(FakeRecognizer()) as client:
        response = _post(client, files={"x": ("a", b"x", "image/png")}, data={"image": "text"})

    assert response.status_code == 422


def test_rejects_empty_image():
    with _client(FakeRecognizer()) as client:
        response = _post(client, _png(b""))

    assert response.status_code == 422


def test_rejects_image_over_limit_but_within_body_limit():
    recognizer = FakeRecognizer()
    with _client(recognizer) as client:
        response = _post(client, _png(b"a" * (MAX_IMAGE_BYTES + 1)))

    assert response.status_code == 413
    assert recognizer.calls == []


def test_rejects_body_over_body_limit():
    with _client(FakeRecognizer()) as client:
        response = _post(client, _png(b"a" * (6 * 1024 * 1024 + 1)))

    assert response.status_code == 413


def test_returns_429_with_retry_after_when_rate_limited():
    with _client(FakeRecognizer(RecognitionRateLimited("x"))) as client:
        response = _post(client, _png())

    assert response.status_code == 429
    assert int(response.headers["retry-after"]) > 0
    assert "message" in response.json()


def test_returns_502_when_recognition_fails():
    with _client(FakeRecognizer(RecognitionFailed("Boom"))) as client:
        response = _post(client, _png())

    assert response.status_code == 502
    assert "Boom" not in response.text
