import asyncio
from unittest.mock import AsyncMock, Mock

import httpx2
import pytest
from fastmcp import FastMCP
from starlette.testclient import TestClient

from domain.revision.ports.reviser import RevisionFailed
from infrastructure.gemini_reviser import GeminiReviser
from presentation.http.auth import Unauthorized
from presentation.http.revision import register_revision_route


def test_revision_route():
    server = FastMCP("test")
    auth = AsyncMock()
    reviser = AsyncMock()
    register_revision_route(server, auth, reviser)
    client = TestClient(server.http_app())
    url = "/api/v1/revisions"
    payload = {"text": "えー、本文", "instruction": "相槌を削除"}
    auth.authenticate.side_effect = Unauthorized
    assert client.post(url, json=payload).status_code == 401
    auth.authenticate.side_effect = None
    assert client.post(url, json={}).status_code == 422
    reviser.revise.assert_not_awaited()
    reviser.revise.return_value = "本文"
    assert client.post(url, json=payload).json() == {"text": "本文"}
    reviser.revise.side_effect = RevisionFailed
    assert client.post(url, json=payload).status_code == 502


def test_reject_incomplete_response(monkeypatch):
    response = Mock()
    candidate = {"content": {"parts": [{"text": "本文"}]}, "finishReason": "MAX_TOKENS"}
    response.json.return_value = {"candidates": [candidate]}
    monkeypatch.setattr(httpx2.AsyncClient, "post", AsyncMock(return_value=response))
    reviser = GeminiReviser("test", "test")
    with pytest.raises(RevisionFailed):
        asyncio.run(reviser.revise("えー、本文", "相槌を削除"))
    candidate["finishReason"] = "STOP"
    assert asyncio.run(reviser.revise("えー、本文", "相槌を削除")) == "本文"
