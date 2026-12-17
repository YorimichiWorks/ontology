import base64
import hashlib
import hmac
import json

from fastmcp import FastMCP
from starlette.testclient import TestClient

from core.config import Settings
from domain.line_bot.entities.knowledge_hit import KnowledgeHit
from domain.line_bot.errors import ReplyFailed
from domain.line_bot.use_cases.reply_to_mention import NOT_FOUND_TEXT, ReplyToMention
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


class _FakeFinder:
    def __init__(self) -> None:
        self.keywords: list[str] = []

    def find(self, keyword: str, limit: int) -> list[KnowledgeHit]:
        self.keywords.append(keyword)
        return []


def _sign(body: bytes, secret: bytes = _SECRET) -> str:
    return base64.b64encode(hmac.new(secret, body, hashlib.sha256).digest()).decode()


def _client(replier: _FakeReplier, finder: _FakeFinder | None = None) -> TestClient:
    server = FastMCP("test")
    register_line_webhook_route(server, _SECRET, ReplyToMention(replier, finder or _FakeFinder()))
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


def _post(
    replier: _FakeReplier,
    events: list[dict],
    signature: str | None = "",
    finder: _FakeFinder | None = None,
):
    body = json.dumps({"destination": "U1", "events": events}).encode()
    headers = {"X-Line-Signature": _sign(body) if signature == "" else signature or ""}
    with _client(replier, finder) as client:
        return client.post(LINE_WEBHOOK_PATH, content=body, headers=headers)


def test_searches_with_text_excluding_mention_and_replies():
    replier = _FakeReplier()
    finder = _FakeFinder()
    response = _post(replier, [_text_event("token-1", True)], finder=finder)
    assert response.status_code == 200
    assert finder.keywords == ["hello"]
    assert replier.calls == [("token-1", NOT_FOUND_TEXT)]


def test_mention_range_is_counted_in_utf16_units():
    replier = _FakeReplier()
    finder = _FakeFinder()
    event = _text_event("t", True)
    event["message"]["text"] = "😀 @bot 検索"
    event["message"]["mention"]["mentionees"][0].update(index=3, length=4)
    _post(replier, [event], finder=finder)
    assert finder.keywords == ["😀  検索"]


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
