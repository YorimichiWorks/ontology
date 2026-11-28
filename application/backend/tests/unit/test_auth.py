import pytest
from fastmcp.server.auth import AccessToken, AuthContext

from app.core.auth import build_auth
from app.core.config import Settings
from app.presentation.mcp.access import allow_emails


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
