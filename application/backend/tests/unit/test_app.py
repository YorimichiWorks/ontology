from unittest.mock import MagicMock

import pytest
from starlette.testclient import TestClient

from core.config import Settings
from main import build_http_app, create_app


@pytest.mark.parametrize(
    ("env", "host", "expected"),
    [
        ("local", "127.0.0.1", 200),
        ("prod", "127.0.0.1", 404),
        ("local", "0.0.0.0", 404),
        ("prod", "0.0.0.0", 404),
    ],
)
def test_docs_only_on_local_loopback(env, host, expected):
    settings = Settings(_env_file=None, app_env=env, host=host)
    with TestClient(build_http_app(settings, auth_enabled=False)) as client:
        for path in ("/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"):
            assert client.get(path).status_code == expected


def test_rest_and_mcp_share_app(monkeypatch):
    monkeypatch.setattr("main.build_neo4j_driver", lambda _: MagicMock())
    monkeypatch.setattr("main.build_transcribe_image", lambda _: MagicMock())
    settings = Settings(
        _env_file=None,
        id_token_audience="frontend",
        frontend_origin="https://app.example.com",
        auth_allowed_emails=["alice@example.com"],
        mcp_path="/custom-mcp",
    )
    with TestClient(create_app(settings), base_url="http://localhost:8000") as client:
        paths = client.get("/openapi.json").json()["paths"]
        assert paths["/api/v1/me"]["get"]["security"] == [{"HTTPBearer": []}]
        assert "/api/v1/notes/{id}" in paths
        for path, operations in paths.items():
            if path.startswith("/api/v1/"):
                for operation in operations.values():
                    responses = operation["responses"]
                    success = responses.get("200") or responses["201"]
                    assert "$ref" in success["content"]["application/json"]["schema"]
        notes = paths["/api/v1/notes"]
        body = notes["post"]["requestBody"]
        assert body["required"]
        assert body["content"]["application/json"]["schema"]["$ref"].endswith("/NoteCreate")
        params = {p["name"]: p["schema"] for p in notes["get"]["parameters"]}
        assert params["limit"]["minimum"] == 1
        assert params["limit"]["maximum"] == 100
        assert params["limit"]["default"] == 20
        assert params["offset"]["minimum"] == 0
        error = notes["post"]["responses"]["422"]["content"]["application/json"]
        assert error["schema"]["$ref"].endswith("/ErrorResponse")
        upload = paths["/api/v1/transcriptions"]["post"]["requestBody"]
        assert "multipart/form-data" in upload["content"]
        assert settings.mcp_path not in paths
        assert client.get("/missing").text == "Not Found"
        wrong_method = client.post("/api/v1/me")
        assert wrong_method.status_code == 405
        assert wrong_method.text == "Method Not Allowed"
        assert client.get("/api/v1/me").status_code == 401
        assert client.post("/api/v1/markdown-conversions").status_code == 401
        assert client.post("/api/v1/notes", content=b"{").status_code == 401
        response = client.post(
            settings.mcp_path,
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
            headers={"Accept": "application/json, text/event-stream"},
        )
        assert response.status_code == 200
        assert "search_graph" in response.text
        assert "mcp-session-id" not in response.headers
        assert response.headers["x-content-type-options"] == "nosniff"
