import base64
import hashlib
import hmac
import json

from fastmcp import FastMCP
from starlette.testclient import TestClient

from core.config import Settings
from domain.line_bot.errors import ReplyFailed
from domain.line_bot.use_cases.reply_to_mention import FIXED_REPLY_TEXT, ReplyToMention
from main import build_http_middleware
from presentation.http.line_webhook import register_line_webhook_route
from presentation.http.paths import LINE_WEBHOOK_PATH

_SECRET = b"channel-secret"


class _FakeReplier:
    def __init__(self, fail: bool = False) -> None:
        self.calls: list[tuple[str, str]] = []
        self._fail = fail

    async def reply(self, reply_token: str, text: str) -> None:
        self.calls.append((reply_token, text))
        if self._fail:
            raise ReplyFailed


def _sign(body: bytes, secret: bytes = _SECRET) -> str:
    return base64.b64encode(hmac.new(secret, body, hashlib.sha256).digest()).decode()


def _client(replier: _FakeReplier) -> TestClient:
    server = FastMCP("test")
    register_line_webhook_route(server, _SECRET, ReplyToMention(replier))
    settings = Settings(_env_file=None)
    app = server.http_app(
        path=settings.mcp_path,
        stateless_http=True,
        middleware=build_http_middleware(settings, auth_enabled=False),
    )
    return TestClient(app, base_url="http://localhost:8000")


def _text_event(token: str, mention_self: bool | None) -> dict:
    message: dict = {"type": "text", "id": "1", "text": "@bot hello"}
    if mention_self is not None:
        message["mention"] = {
            "mentionees": [{"index": 0, "length": 4, "type": "user", "isSelf": mention_self}]
        }
    return {"type": "message", "replyToken": token, "message": message}


def _post(replier: _FakeReplier, events: list[dict], signature: str | None = ""):
    body = json.dumps({"destination": "U1", "events": events}).encode()
    headers = {"X-Line-Signature": _sign(body) if signature == "" else signature or ""}
    with _client(replier) as client:
        return client.post(LINE_WEBHOOK_PATH, content=body, headers=headers)


def test_replies_fixed_text_to_mention_of_bot():
    replier = _FakeReplier()
    response = _post(replier, [_text_event("token-1", True)])
    assert response.status_code == 200
    assert replier.calls == [("token-1", FIXED_REPLY_TEXT)]


def test_ignores_message_without_mention():
    replier = _FakeReplier()
    assert _post(replier, [_text_event("t", None)]).status_code == 200
    assert replier.calls == []


def test_ignores_mention_of_other_user():
    replier = _FakeReplier()
    assert _post(replier, [_text_event("t", False)]).status_code == 200
    assert replier.calls == []


def test_ignores_non_message_event():
    replier = _FakeReplier()
    assert _post(replier, [{"type": "follow", "replyToken": "t"}]).status_code == 200
    assert replier.calls == []


def test_accepts_verification_request_without_events():
    replier = _FakeReplier()
    assert _post(replier, []).status_code == 200
    assert replier.calls == []


def test_replies_to_each_mention_in_one_request():
    replier = _FakeReplier()
    _post(replier, [_text_event("a", True), _text_event("b", None), _text_event("c", True)])
    assert [token for token, _ in replier.calls] == ["a", "c"]


def test_rejects_wrong_signature():
    replier = _FakeReplier()
    response = _post(replier, [_text_event("t", True)], signature="invalid")
    assert response.status_code == 401
    assert replier.calls == []


def test_rejects_missing_signature():
    replier = _FakeReplier()
    assert _post(replier, [_text_event("t", True)], signature=None).status_code == 401
    assert replier.calls == []


def test_rejects_body_signed_with_other_secret():
    replier = _FakeReplier()
    body = json.dumps({"events": [_text_event("t", True)]}).encode()
    with _client(replier) as client:
        response = client.post(
            LINE_WEBHOOK_PATH,
            content=body,
            headers={"X-Line-Signature": _sign(body, b"other")},
        )
    assert response.status_code == 401
    assert replier.calls == []


def test_returns_400_for_signed_malformed_body():
    body = b"not json"
    replier = _FakeReplier()
    with _client(replier) as client:
        response = client.post(
            LINE_WEBHOOK_PATH, content=body, headers={"X-Line-Signature": _sign(body)}
        )
    assert response.status_code == 400
    assert replier.calls == []


def test_continues_after_reply_failure_and_returns_200():
    replier = _FakeReplier(fail=True)
    response = _post(replier, [_text_event("a", True), _text_event("b", True)])
    assert response.status_code == 200
    assert len(replier.calls) == 2


def test_rejects_body_over_default_limit_before_verification():
    replier = _FakeReplier()
    with _client(replier) as client:
        response = client.post(
            LINE_WEBHOOK_PATH,
            content=b"x" * (64 * 1024 + 1),
            headers={"X-Line-Signature": "x"},
        )
    assert response.status_code == 413
