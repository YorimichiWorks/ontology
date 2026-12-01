import pytest
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from presentation.mcp.rate_limit import RateLimitMiddleware


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def _client(
    clock: FakeClock, limit: int = 2, max_clients: int = 100, register_limit: int = 100
) -> TestClient:
    paths = ["/register", "/authorize", "/token", "/mcp"]
    app = Starlette(
        routes=[Route(path, lambda _: PlainTextResponse("ok")) for path in paths],
        middleware=[
            Middleware(
                RateLimitMiddleware,
                limit=limit,
                register_limit=register_limit,
                max_clients=max_clients,
                clock=clock,
            )
        ],
    )
    return TestClient(app)


def _get(client: TestClient, path: str, forwarded_for: str = "203.0.113.1"):
    return client.get(path, headers={"X-Forwarded-For": forwarded_for})


@pytest.mark.parametrize("path", ["/register", "/authorize", "/token"])
def test_rejects_requests_over_limit(path):
    client = _client(FakeClock())

    statuses = [_get(client, path).status_code for _ in range(3)]

    assert statuses == [200, 200, 429]


def test_limit_is_shared_between_oauth_paths():
    client = _client(FakeClock())
    _get(client, "/register")
    _get(client, "/authorize")

    assert _get(client, "/token").status_code == 429


def test_allows_requests_again_after_window():
    clock = FakeClock()
    client = _client(clock)
    _get(client, "/token")
    clock.now += 30
    _get(client, "/token")

    rejected = _get(client, "/token")
    assert rejected.headers["Retry-After"] == "30"

    clock.now += 30
    assert _get(client, "/token").status_code == 200
    assert _get(client, "/token").status_code == 429


def test_counts_each_client_separately():
    client = _client(FakeClock(), limit=1)
    _get(client, "/token", "203.0.113.1")

    assert _get(client, "/token", "203.0.113.2").status_code == 200


def test_ignores_spoofed_forwarded_values():
    client = _client(FakeClock(), limit=1)
    _get(client, "/token", "198.51.100.1, 203.0.113.1")

    assert _get(client, "/token", "198.51.100.2, 203.0.113.1").status_code == 429


def test_does_not_limit_other_paths():
    client = _client(FakeClock(), limit=1)

    assert [_get(client, "/mcp").status_code for _ in range(3)] == [200, 200, 200]


def test_forgets_oldest_client_when_full():
    client = _client(FakeClock(), limit=1, max_clients=1)
    _get(client, "/token", "203.0.113.1")
    _get(client, "/token", "203.0.113.2")

    assert _get(client, "/token", "203.0.113.1").status_code == 200


@pytest.mark.parametrize(
    ("first", "second", "status"),
    [
        ("2001:db8:1:2::1", "2001:db8:1:2:ffff:ffff:ffff:ffff", 429),
        ("2001:db8:1:2::1", "2001:db8:1:3::1", 200),
        ("::ffff:203.0.113.1", "::ffff:203.0.113.2", 200),
        ("::ffff:203.0.113.1", "203.0.113.1", 429),
    ],
)
def test_groups_ipv6_clients_by_prefix(first, second, status):
    client = _client(FakeClock(), limit=1)
    _get(client, "/token", first)

    assert _get(client, "/token", second).status_code == status


def test_limits_registrations_across_clients():
    clock = FakeClock()
    client = _client(clock, register_limit=2)

    statuses = [_get(client, "/register", f"203.0.113.{i}").status_code for i in range(3)]

    assert statuses == [200, 200, 429]
    assert _get(client, "/token", "203.0.113.9").status_code == 200

    clock.now += 60
    assert _get(client, "/register").status_code == 200


def test_rejected_client_does_not_use_registration_quota():
    client = _client(FakeClock(), limit=1, register_limit=2)
    _get(client, "/register", "203.0.113.1")
    _get(client, "/register", "203.0.113.1")

    assert _get(client, "/register", "203.0.113.2").status_code == 200
