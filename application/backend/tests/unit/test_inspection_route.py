import asyncio
import threading

import pytest
from fastmcp import FastMCP
from starlette.requests import Request
from starlette.testclient import TestClient

from core.config import Settings
from domain.knowledge_graph.entities.finding import Finding
from domain.knowledge_graph.errors import GraphUnavailableError, InvalidSnapshotError
from domain.knowledge_graph.use_cases.inspect_graph import InspectionReport
from main import build_http_middleware
from presentation.http.auth import (
    IdTokenAuthenticator,
    IdTokenUnavailable,
    InvalidIdToken,
)
from presentation.http.inspection import create_inspection_handler, register_inspection_route
from presentation.http.paths import INSPECTIONS_PATH

_ORIGIN = "https://app.example.com"
_REPORT = InspectionReport(
    note_count=2,
    source_count=1,
    tag_count=3,
    findings=(Finding("unused-tag", "warning", ("読書",), "使われていないタグ"),),
)


class _FakeVerifier:
    def verify(self, token: str) -> dict:
        if token == "invalid":
            raise InvalidIdToken("invalid")
        if token == "unavailable":
            raise IdTokenUnavailable("certs")
        return {"email": f"{token}@example.com", "email_verified": True}


class _FakeInspectGraph:
    def __init__(self, result=_REPORT):
        self.result = result
        self.calls = 0

    def execute(self):
        self.calls += 1
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def _authenticator() -> IdTokenAuthenticator:
    return IdTokenAuthenticator(_FakeVerifier(), ["alice@example.com"])


def _post(inspect_graph, token: str | None = "alice"):
    server = FastMCP("test")
    register_inspection_route(server, _authenticator(), inspect_graph)
    settings = Settings(_env_file=None, frontend_origin=_ORIGIN)
    app = server.http_app(
        path=settings.mcp_path,
        stateless_http=True,
        middleware=build_http_middleware(settings, auth_enabled=False),
    )
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    with TestClient(app, base_url="http://localhost:8000") as client:
        return client.post(INSPECTIONS_PATH, headers=headers)


def test_returns_counts_and_findings():
    inspect_graph = _FakeInspectGraph()

    response = _post(inspect_graph)

    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    body = response.json()
    assert body["counts"] == {"notes": 2, "sources": 1, "tags": 3}
    assert body["findings"] == [
        {
            "rule": "unused-tag",
            "severity": "warning",
            "targets": ["読書"],
            "message": "使われていないタグ",
        }
    ]
    assert body["generated_at"].endswith("+00:00")
    assert inspect_graph.calls == 1


@pytest.mark.parametrize("token", [None, "invalid"])
def test_rejects_unauthenticated_users_without_inspecting(token):
    inspect_graph = _FakeInspectGraph()

    response = _post(inspect_graph, token)

    assert response.status_code == 401
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["www-authenticate"] == "Bearer"
    assert inspect_graph.calls == 0


@pytest.mark.parametrize("error", [GraphUnavailableError("secret-host"), InvalidSnapshotError("x")])
def test_returns_503_without_internal_details(error):
    response = _post(_FakeInspectGraph(error))

    assert response.status_code == 503
    assert "secret-host" not in response.text
    assert "message" in response.json()


def test_rejects_a_second_inspection_while_one_is_running():
    release = threading.Event()

    class _BlockingInspectGraph:
        def execute(self):
            release.wait(timeout=5)
            return _REPORT

    handler = create_inspection_handler(_authenticator(), _BlockingInspectGraph())

    def request() -> Request:
        return Request(
            {
                "type": "http",
                "method": "POST",
                "headers": [(b"authorization", b"Bearer alice")],
            }
        )

    async def scenario():
        first = asyncio.create_task(handler(request()))
        await asyncio.sleep(0.2)
        second = await handler(request())
        release.set()
        return await first, second

    first, second = asyncio.run(scenario())

    assert first.status_code == 200
    assert second.status_code == 429
    assert second.headers["retry-after"] == "5"


def test_returns_503_without_inspecting_when_token_cannot_be_verified():
    inspect_graph = _FakeInspectGraph()

    response = _post(inspect_graph, token="unavailable")

    assert response.status_code == 503
    assert inspect_graph.calls == 0


def test_forbidden_user_cannot_start_inspection():
    inspect_graph = _FakeInspectGraph()
    response = _post(inspect_graph, "mallory")
    assert response.status_code == 403
    assert "www-authenticate" not in response.headers
    assert inspect_graph.calls == 0
