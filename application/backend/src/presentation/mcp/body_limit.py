from collections.abc import Mapping

from mcp.server.transport_security import RequestBodyLimitMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send


class BodyLimitMiddleware:
    """リクエストボディの大きさを制限し、超える場合は 413 を返す。

    FastMCP が差し替える OAuth のエンドポイントには SDK の制限が付かないため、
    パスごとの上限を指定したもの以外は、すべて小さい既定の上限にする。
    """

    def __init__(self, app: ASGIApp, limits: Mapping[str, int], default_limit: int) -> None:
        self._default = RequestBodyLimitMiddleware(app, default_limit)
        self._by_path = {
            path.rstrip("/"): RequestBodyLimitMiddleware(app, limit)
            for path, limit in limits.items()
        }

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        app = self._default
        if scope["type"] == "http":
            app = self._by_path.get(scope["path"].rstrip("/"), self._default)
        await app(scope, receive, send)
