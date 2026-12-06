import logging
import time
import uuid

import structlog
from fastmcp.exceptions import AuthorizationError, NotFoundError, ToolError, ValidationError
from fastmcp.server.dependencies import get_access_token, get_http_headers
from fastmcp.server.middleware import CallNext, Middleware, MiddlewareContext
from pydantic import ValidationError as PydanticValidationError

from domain.knowledge_graph.errors import (
    DuplicateKnowledgeError,
    GraphUnavailableError,
    InvalidKnowledgeError,
    InvalidSearchError,
    KnowledgeNotFoundError,
    SourceReferencedError,
    TagReferencedError,
)
from domain.knowledge_graph.limits import MAX_ID_LENGTH

logger = structlog.get_logger(__name__)

# 引数の id を記録するツール。ほかの引数と戻り値は記録しない。
_ID_TOOLS = frozenset({"update_note", "update_source", "delete_note", "delete_source"})
_BUSINESS_ERRORS = (
    DuplicateKnowledgeError,
    InvalidKnowledgeError,
    InvalidSearchError,
    KnowledgeNotFoundError,
    SourceReferencedError,
    TagReferencedError,
)


class ToolLoggingMiddleware(Middleware):
    """ツールの呼び出しごとに、結果と所要時間を1件記録する。

    認可の拒否も記録するため、AuthMiddleware より外側に登録する。
    """

    async def on_call_tool(self, context: MiddlewareContext, call_next: CallNext):
        token = get_access_token()
        user_id = token.claims.get("sub") if token else None
        # ツール内で出るログにも同じ項目が付くように紐づける。
        with structlog.contextvars.bound_contextvars(request_id=_request_id(), user_id=user_id):
            tool = context.message.name
            fields = {"tool": tool}
            target = (context.message.arguments or {}).get("id")
            if tool in _ID_TOOLS and isinstance(target, str):
                fields["id"] = target[:MAX_ID_LENGTH]

            start = time.perf_counter()
            try:
                result = await call_next(context)
            except Exception as e:
                level, outcome, error_type = _classify(e)
                _record(level, start, outcome=outcome, error_type=error_type, **fields)
                raise
            _record(logging.INFO, start, outcome="success", **fields)
            return result


def _record(level: int, start: float, **fields: str) -> None:
    duration_ms = round((time.perf_counter() - start) * 1000, 2)
    logger.log(level, "tool_call", duration_ms=duration_ms, **fields)


def _classify(error: Exception) -> tuple[int, str, str]:
    """ログのレベル、結果の区分、元の例外の型名を返す。例外の文面は使わない。"""
    cause = error.__cause__ if isinstance(error, ToolError) else None
    original = cause or error
    name = type(original).__name__
    if isinstance(original, AuthorizationError):
        return logging.WARNING, "denied", name
    if isinstance(original, ValidationError | PydanticValidationError):
        return logging.WARNING, "invalid_arguments", name
    if isinstance(original, (*_BUSINESS_ERRORS, NotFoundError)):
        return logging.WARNING, "rejected", name
    if isinstance(original, GraphUnavailableError):
        return logging.ERROR, "unavailable", name
    return logging.ERROR, "error", name


def _request_id() -> str:
    """Cloud Run のトレース ID を返す。ない場合は採番する。"""
    trace = get_http_headers(include_all=True).get("x-cloud-trace-context", "")
    return trace.split("/", 1)[0][:64] or uuid.uuid4().hex
