import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import asdict
from datetime import UTC, datetime

import structlog
from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from domain.knowledge_graph.errors import GraphUnavailableError, InvalidSnapshotError
from domain.knowledge_graph.use_cases.inspect_graph import InspectGraph
from presentation.http.auth import IdTokenAuthenticator, IdTokenUnavailable, Unauthorized
from presentation.http.auth_unavailable import auth_unavailable_response
from presentation.http.paths import INSPECTIONS_PATH

logger = structlog.get_logger(__name__)

# 実行中に再度押された場合に、待ってもらう秒数
_RETRY_AFTER_SECONDS = 5

_Handler = Callable[[Request], Awaitable[Response]]


def _error(status: int, message: str, headers: dict[str, str] | None = None) -> JSONResponse:
    return JSONResponse({"message": message}, status_code=status, headers=headers)


def create_inspection_handler(
    authenticator: IdTokenAuthenticator, inspect_graph: InspectGraph
) -> _Handler:
    """グラフ全体の検査を実行する。全件を読むため、同時には1つだけ実行する。"""
    running = asyncio.Lock()

    async def handler(request: Request) -> Response:
        try:
            await authenticator.authenticate(request.headers.get("authorization"))
        except IdTokenUnavailable as e:
            return auth_unavailable_response(e)
        except Unauthorized:
            return _error(401, "認証に失敗しました。", {"WWW-Authenticate": "Bearer"})

        if running.locked():
            return _error(
                429,
                "検査を実行中です。しばらくしてから再試行してください。",
                {"Retry-After": str(_RETRY_AFTER_SECONDS)},
            )
        async with running:
            try:
                report = await asyncio.to_thread(inspect_graph.execute)
            except (GraphUnavailableError, InvalidSnapshotError) as e:
                # 原因の詳細には接続先やデータが含まれ得るため、型名だけを残す。
                logger.warning(
                    "inspection_failed",
                    error=type(e).__name__,
                    cause=type(e.__cause__).__name__,
                )
                return _error(503, "検査に失敗しました。時間をおいて再試行してください。")

        return JSONResponse(
            {
                "generated_at": datetime.now(UTC).isoformat(),
                "counts": {
                    "notes": report.note_count,
                    "sources": report.source_count,
                    "tags": report.tag_count,
                },
                "findings": [asdict(finding) for finding in report.findings],
            }
        )

    return handler


def register_inspection_route(
    mcp: FastMCP, authenticator: IdTokenAuthenticator, inspect_graph: InspectGraph
) -> None:
    mcp.custom_route(INSPECTIONS_PATH, methods=["POST"])(
        create_inspection_handler(authenticator, inspect_graph)
    )
