import asyncio
import io
import json
import logging
from unittest.mock import MagicMock

import pytest
import structlog
from fastapi import FastAPI
from fastmcp import Client
from fastmcp.server.auth import AccessToken
from fastmcp.server.auth.providers.jwt import StaticTokenVerifier
from test_mcp_server import _container

from core.logging_config import configure_logging
from domain.knowledge_graph.errors import GraphUnavailableError, KnowledgeNotFoundError
from presentation.mcp import tool_logging
from presentation.mcp.server import create_mcp_server


@pytest.fixture
def read_logs():
    """ログを設定し、出力された JSON を読む関数を返す。終了後に設定を戻す。"""
    names = ("", "core", "domain", "infrastructure", "presentation", "fastmcp")
    names += ("httpx", "httpx2", "httpcore", "httpcore2")
    names += ("uvicorn", "uvicorn.error", "uvicorn.access")
    loggers = [logging.getLogger(name) for name in names]
    saved = [(x, x.handlers[:], x.level, x.propagate, x.filters[:]) for x in loggers]
    configure_logging("INFO")
    # pytest の標準出力の差し替えに依存しないよう、出力先をバッファにする。
    buffer = io.StringIO()
    logging.getLogger().handlers[0].setStream(buffer)

    yield lambda: [json.loads(line) for line in buffer.getvalue().splitlines()]

    for logger, handlers, level, propagate, filters in saved:
        logger.handlers, logger.propagate, logger.filters = handlers, propagate, filters
        logger.setLevel(level)
    logging.captureWarnings(False)
    structlog.reset_defaults()


def _call(tool, arguments, use_case, name=None):
    server = create_mcp_server(FastAPI(), _container(**{name or tool: use_case}))

    async def call():
        async with Client(server) as client:
            return await client.call_tool(tool, arguments, raise_on_error=False)

    return asyncio.run(call())


def _tool_call(logs):
    [entry] = [log for log in logs if log["message"] == "tool_call"]
    return entry


def test_writes_one_json_line_with_traceback(read_logs):
    try:
        raise RuntimeError("原因")
    except RuntimeError:
        logging.getLogger("some.library").exception("失敗")

    [entry] = read_logs()

    assert entry["severity"] == "ERROR"
    assert entry["message"] == "失敗"
    assert "RuntimeError: 原因" in entry["exception"]


def test_drops_query_string_from_access_log(read_logs):
    logging.getLogger("uvicorn.access").info(
        '%s - "%s %s HTTP/%s" %d', "client", "GET", "/auth/callback?code=secret", "1.1", 302
    )

    [entry] = read_logs()

    assert "/auth/callback" in entry["message"]
    assert "secret" not in entry["message"]


def test_records_success_without_arguments_or_email(read_logs, monkeypatch):
    token = AccessToken(
        token="secret-token",
        client_id="c",
        scopes=[],
        claims={"sub": "user-1", "email": "a@example.com"},
    )
    monkeypatch.setattr(tool_logging, "get_access_token", lambda: token)

    _call("list_notes", {"tag": "secret-tag"}, MagicMock())
    logs = read_logs()
    entry = _tool_call(logs)

    assert entry["severity"] == "INFO"
    assert entry["outcome"] == "success"
    assert entry["tool"] == "list_notes"
    assert entry["user_id"] == "user-1"
    assert entry["request_id"]
    assert entry["duration_ms"] >= 0
    output = json.dumps(logs)
    assert not any(x in output for x in ("secret-tag", "secret-token", "a@example.com"))


@pytest.mark.parametrize(
    ("error", "severity", "outcome", "error_type"),
    [
        (KnowledgeNotFoundError("x"), "WARNING", "rejected", "KnowledgeNotFoundError"),
        (GraphUnavailableError("x"), "ERROR", "unavailable", "GraphUnavailableError"),
        (RuntimeError("x"), "ERROR", "error", "RuntimeError"),
    ],
)
def test_classifies_failures(read_logs, error, severity, outcome, error_type):
    use_case = MagicMock()
    use_case.execute.side_effect = error

    _call("list_tags", {}, use_case)
    entry = _tool_call(read_logs())

    assert (entry["severity"], entry["outcome"], entry["error_type"]) == (
        severity,
        outcome,
        error_type,
    )


def test_records_invalid_arguments_without_values(read_logs):
    _call("search_graph", {"name": "secret" * 100}, MagicMock(), "search_related_nodes")
    logs = read_logs()

    assert _tool_call(logs)["outcome"] == "invalid_arguments"
    assert "secretsecret" not in json.dumps(logs)


def test_links_connection_failure_to_tool_call(read_logs):
    use_case = MagicMock()
    error = GraphUnavailableError("private-query")
    error.__cause__ = RuntimeError("bolt://private-host private-token")
    use_case.execute.side_effect = error

    result = _call("list_notes", {"tag": "private-tag"}, use_case)
    logs = read_logs()
    [failure] = [log for log in logs if log["message"] == "graph_access_failed"]

    assert failure["request_id"] == _tool_call(logs)["request_id"]
    assert failure["error_type"] == "GraphUnavailableError"
    assert failure["cause"] == "RuntimeError"
    assert failure["severity"] == "ERROR"
    assert result.is_error
    assert (
        result.content[0].text == "ナレッジグラフに接続できません。時間をおいて再試行してください。"
    )
    assert "private-" not in json.dumps(logs) + str(result)
    assert all("exception" not in entry for entry in logs)


def test_records_authorization_denial(read_logs):
    # インメモリの接続は認可を省くため、ミドルウェアの順序は HTTP と同じ経路で確かめる。
    server = create_mcp_server(
        FastAPI(), _container(), auth=StaticTokenVerifier(tokens={}), allowed_emails=[]
    )
    kinds = [type(m).__name__ for m in server.middleware]

    assert kinds.index("ToolLoggingMiddleware") < kinds.index("AuthMiddleware")
    assert tool_logging._classify(tool_logging.AuthorizationError("x"))[:2] == (
        logging.WARNING,
        "denied",
    )
