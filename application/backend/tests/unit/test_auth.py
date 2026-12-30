import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest
from cryptography.fernet import Fernet
from fastmcp.server.auth import AccessToken, AuthContext
from key_value.aio.stores.memory import MemoryStore
from mcp.server.auth.provider import RegistrationError
from mcp.shared.auth import OAuthClientInformationFull

from core.auth import (
    build_auth,
    build_firestore_store,
    build_id_token_authenticator,
)
from core.config import Settings
from presentation.http.auth import Forbidden
from presentation.mcp.access import allow_emails


def _context(email: str, verified: object) -> AuthContext:
    token = AccessToken(
        token="t",
        client_id="c",
        scopes=[],
        claims={"email": email, "email_verified": verified},
    )
    return AuthContext(token=token, component=None)


@pytest.mark.parametrize(
    ("email", "verified", "expected"),
    [
        ("me@example.com", "true", True),
        ("ME@example.com", True, True),
        ("other@example.com", "true", False),
        ("me@example.com", "false", False),
        ("me@example.com", None, False),
    ],
)
def test_allow_emails(email, verified, expected):
    check = allow_emails(["me@example.com"])
    assert check(_context(email, verified)) is expected


def test_allow_emails_rejects_missing_token():
    check = allow_emails(["me@example.com"])
    assert check(AuthContext(token=None, component=None)) is False


def test_build_auth_allows_no_auth_on_loopback():
    assert build_auth(Settings(_env_file=None, host="127.0.0.1")) is None


def test_build_auth_rejects_no_auth_on_public_host():
    with pytest.raises(ValueError):
        build_auth(Settings(_env_file=None, host="0.0.0.0"))


def test_build_auth_rejects_partial_settings():
    with pytest.raises(ValueError, match="GOOGLE_CLIENT_SECRET"):
        build_auth(Settings(_env_file=None, google_client_id="id"))


def test_build_id_token_authenticator_verifies_with_audience(monkeypatch):
    received = []

    def verify(token, request, audience):
        received.append((token, audience))
        return {"email": "me@example.com", "email_verified": True}

    monkeypatch.setattr("google.oauth2.id_token.verify_oauth2_token", verify)
    authenticator = build_id_token_authenticator(
        Settings(
            _env_file=None,
            id_token_audience="audience",
            frontend_origin="https://app.example.com",
            auth_allowed_emails=["me@example.com"],
        )
    )

    email = asyncio.run(authenticator.authenticate("Bearer token"))

    assert email == "me@example.com"
    assert received == [("token", "audience")]


@pytest.mark.parametrize(
    ("key", "unchanged"),
    [
        ("https://chatgpt.com/oauth/client.json", False),
        ("0b8f6c1e-1111-2222-3333-444455556666", True),
    ],
)
def test_firestore_store_uses_valid_document_id(monkeypatch, key, unchanged):
    client = MagicMock()
    document = client.collection.return_value.document
    document.return_value.get = AsyncMock(
        return_value=MagicMock(to_dict=MagicMock(return_value=None))
    )
    monkeypatch.setattr("google.cloud.firestore.AsyncClient", lambda **_: client)
    store = build_firestore_store("db")

    asyncio.run(store.get(key=key, collection="mcp-oauth-proxy-clients"))

    document_id = document.call_args.args[0]
    assert "/" not in document_id
    assert (document_id == key) is unchanged
    client.collection.assert_called_with("mcp-oauth-proxy-clients")


@pytest.mark.parametrize(
    ("redirect_uri", "allowed"),
    [
        ("https://chatgpt.com/connector/oauth/abc123", True),
        ("https://chatgpt.com/connector_platform_oauth_redirect", True),
        ("https://chatgpt.com/other", False),
        ("https://chatgpt.com.example.com/connector/oauth/abc123", False),
        ("https://example.com/connector/oauth/abc123", False),
        ("http://localhost:3000/callback", False),
    ],
)
def test_build_auth_restricts_redirect_uris(monkeypatch, redirect_uri, allowed):
    monkeypatch.setattr("core.auth.build_firestore_store", lambda _: MemoryStore())
    settings = Settings(
        _env_file=None,
        google_client_id="id",
        google_client_secret="secret",
        auth_base_url="https://backend.example.com",
        auth_allowed_emails=["me@example.com"],
        auth_signing_key="signing-key-for-test",
        auth_storage_key=Fernet.generate_key().decode(),
        firestore_database="db",
    )
    provider = build_auth(settings)
    client = OAuthClientInformationFull(client_id="client", redirect_uris=[redirect_uri])

    if allowed:
        asyncio.run(provider.register_client(client))
    else:
        with pytest.raises(RegistrationError):
            asyncio.run(provider.register_client(client))


def test_rest_rejects_agent_even_if_listed_as_user(monkeypatch):
    monkeypatch.setattr(
        "google.oauth2.id_token.verify_oauth2_token",
        lambda token, request, audience: {"email": "agent@example.com", "email_verified": True},
    )
    authenticator = build_id_token_authenticator(
        Settings(
            _env_file=None,
            id_token_audience="audience",
            frontend_origin="https://app.example.com",
            auth_allowed_emails=["agent@example.com"],
            auth_service_account_emails=["AGENT@example.com"],
        )
    )
    with pytest.raises(Forbidden):
        asyncio.run(authenticator.authenticate("Bearer token"))
