import pytest

from infrastructure import google_id_token_verifier as verifier
from presentation.http.auth import InvalidIdToken

_AUDIENCE = "client.apps.googleusercontent.com"


def test_returns_claims_verified_by_google(monkeypatch):
    calls = []

    def fake_verify(token, request, audience):
        calls.append((token, audience))
        return {"email": "alice@example.com"}

    monkeypatch.setattr(verifier.id_token, "verify_oauth2_token", fake_verify)

    claims = verifier.GoogleIdTokenVerifier(_AUDIENCE).verify("token-1")

    assert claims == {"email": "alice@example.com"}
    assert calls == [("token-1", _AUDIENCE)]


@pytest.mark.parametrize(
    "reason", ["Token expired", "Wrong recipient, audience mismatch"]
)
def test_rejects_token_that_google_rejects(monkeypatch, reason):
    def fake_verify(token, request, audience):
        raise ValueError(reason)

    monkeypatch.setattr(verifier.id_token, "verify_oauth2_token", fake_verify)

    with pytest.raises(InvalidIdToken):
        verifier.GoogleIdTokenVerifier(_AUDIENCE).verify("token")


class _Response:
    def __init__(self, status: int) -> None:
        self.status = status


def test_caches_successful_certs_response_until_ttl(monkeypatch):
    now = [0.0]
    requests = []

    def fake_request(url, method="GET", **kwargs):
        requests.append(url)
        return _Response(200)

    cached = verifier._CachingRequest(clock=lambda: now[0])
    monkeypatch.setattr(cached, "_request", fake_request)

    cached("https://certs")
    cached("https://certs")
    now[0] = verifier._CERTS_TTL_SECONDS + 1
    cached("https://certs")

    assert requests == ["https://certs", "https://certs"]


def test_does_not_cache_failed_certs_response(monkeypatch):
    requests = []

    def fake_request(url, method="GET", **kwargs):
        requests.append(url)
        return _Response(500)

    cached = verifier._CachingRequest()
    monkeypatch.setattr(cached, "_request", fake_request)

    cached("https://certs")
    cached("https://certs")

    assert len(requests) == 2
