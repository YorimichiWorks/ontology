from mcp.server.transport_security import RequestBodyLimitMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send


class BodyLimitMiddleware:
    """リクエストボディの大きさを制限し、超える場合は 413 を返す。

    FastMCP が差し替える OAuth のエンドポイントには SDK の制限が付かないため、
    MCP のエンドポイント以外はすべて小さい上限にする。
    """

    def __init__(self, app: ASGIApp, mcp_path: str, mcp_limit: int, other_limit: int) -> None:
        self._mcp_path = mcp_path.rstrip("/")
        self._mcp = RequestBodyLimitMiddleware(app, mcp_limit)
        self._other = RequestBodyLimitMiddleware(app, other_limit)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        is_mcp = scope["type"] == "http" and scope["path"].rstrip("/") == self._mcp_path
        app = self._mcp if is_mcp else self._other
        await app(scope, receive, send)
