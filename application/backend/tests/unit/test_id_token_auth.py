import asyncio

import pytest

from presentation.http import auth
from presentation.http.auth import IdTokenAuthenticator, Unauthorized

_AUDIENCE = "client.apps.googleusercontent.com"


def _authenticator(monkeypatch, claims=None, error=None) -> tuple[IdTokenAuthenticator, list]:
    calls = []

    def fake_verify(token, request, audience):
        calls.append((token, audience))
        if error is not None:
            raise error
        return claims

    monkeypatch.setattr(auth.id_token, "verify_oauth2_token", fake_verify)
    return IdTokenAuthenticator(_AUDIENCE, ["Alice@Example.com"]), calls


def _authenticate(authenticator, header):
    return asyncio.run(authenticator.authenticate(header))


def test_returns_email_of_allowed_user(monkeypatch):
    authenticator, calls = _authenticator(
        monkeypatch, {"email": "alice@example.com", "email_verified": True}
    )

    assert _authenticate(authenticator, "Bearer token-1") == "alice@example.com"
    assert calls == [("token-1", _AUDIENCE)]


def test_matches_email_ignoring_case(monkeypatch):
    authenticator, _ = _authenticator(
        monkeypatch, {"email": "ALICE@example.com", "email_verified": True}
    )

    assert _authenticate(authenticator, "bearer token") == "alice@example.com"


@pytest.mark.parametrize("header", [None, "", "Bearer", "Bearer  ", "Basic abc", "token"])
def test_rejects_missing_or_malformed_header(monkeypatch, header):
    authenticator, calls = _authenticator(monkeypatch, {})

    with pytest.raises(Unauthorized):
        _authenticate(authenticator, header)
    assert calls == []


@pytest.mark.parametrize("reason", ["Token expired", "Wrong recipient, audience mismatch"])
def test_rejects_token_that_google_rejects(monkeypatch, reason):
    authenticator, _ = _authenticator(monkeypatch, error=ValueError(reason))

    with pytest.raises(Unauthorized):
        _authenticate(authenticator, "Bearer token")


@pytest.mark.parametrize(
    "claims",
    [
        {"email": "alice@example.com", "email_verified": False},
        {"email": "alice@example.com", "email_verified": "true"},
        {"email": "alice@example.com"},
        {"email": "mallory@example.com", "email_verified": True},
        {"email_verified": True},
    ],
)
def test_rejects_unverified_or_unlisted_email(monkeypatch, claims):
    authenticator, _ = _authenticator(monkeypatch, claims)

    with pytest.raises(Unauthorized):
        _authenticate(authenticator, "Bearer token")


class _Response:
    def __init__(self, status: int) -> None:
        self.status = status


def test_caches_successful_certs_response_until_ttl(monkeypatch):
    now = [0.0]
    requests = []

    def fake_request(url, method="GET", **kwargs):
        requests.append(url)
        return _Response(200)

    cached = auth._CachingRequest(clock=lambda: now[0])
    monkeypatch.setattr(cached, "_request", fake_request)

    cached("https://certs")
    cached("https://certs")
    now[0] = auth._CERTS_TTL_SECONDS + 1
    cached("https://certs")

    assert requests == ["https://certs", "https://certs"]


def test_does_not_cache_failed_certs_response(monkeypatch):
    requests = []

    def fake_request(url, method="GET", **kwargs):
        requests.append(url)
        return _Response(500)

    cached = auth._CachingRequest()
    monkeypatch.setattr(cached, "_request", fake_request)

    cached("https://certs")
    cached("https://certs")

    assert len(requests) == 2
