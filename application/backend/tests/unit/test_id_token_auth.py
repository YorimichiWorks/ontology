import asyncio

import pytest

from presentation.http.auth import (
    IdTokenAuthenticator,
    InvalidIdToken,
    Unauthorized,
)

class _FakeVerifier:
    def __init__(self, claims=None, error=None) -> None:
        self._claims = claims
        self._error = error
        self.calls = []

    def verify(self, token: str) -> dict:
        self.calls.append(token)
        if self._error is not None:
            raise self._error
        return self._claims


def _authenticator(claims=None, error=None):
    verifier = _FakeVerifier(claims, error)
    return IdTokenAuthenticator(verifier, ["Alice@Example.com"]), verifier.calls


def _authenticate(authenticator, header):
    return asyncio.run(authenticator.authenticate(header))


def test_returns_email_of_allowed_user(monkeypatch):
    authenticator, calls = _authenticator(
        {"email": "alice@example.com", "email_verified": True}
    )

    assert _authenticate(authenticator, "Bearer token-1") == "alice@example.com"
    assert calls == ["token-1"]


def test_matches_email_ignoring_case(monkeypatch):
    authenticator, _ = _authenticator(
        {"email": "ALICE@example.com", "email_verified": True}
    )

    assert _authenticate(authenticator, "bearer token") == "alice@example.com"


@pytest.mark.parametrize("header", [None, "", "Bearer", "Bearer  ", "Basic abc", "token"])
def test_rejects_missing_or_malformed_header(header):
    authenticator, calls = _authenticator({})

    with pytest.raises(Unauthorized):
        _authenticate(authenticator, header)
    assert calls == []


@pytest.mark.parametrize("reason", ["Token expired", "Wrong recipient, audience mismatch"])
def test_rejects_token_that_google_rejects(reason):
    authenticator, _ = _authenticator(error=InvalidIdToken(reason))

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
def test_rejects_unverified_or_unlisted_email(claims):
    authenticator, _ = _authenticator(claims)

    with pytest.raises(Unauthorized):
        _authenticate(authenticator, "Bearer token")
