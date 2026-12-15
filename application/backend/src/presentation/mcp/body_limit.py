from collections.abc import Mapping

from mcp.server.transport_security import RequestBodyLimitMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send


class BodyLimitMiddleware:
    """リクエストボディの大きさを制限し、超える場合は 413 を返す。

    FastMCP が差し替える OAuth のエンドポイントには SDK の制限が付かないため、
    パスごとの上限を指定したもの以外は、すべて小さい既定の上限にする。
    """

    def __init__(
        self,
        app: ASGIApp,
        limits: Mapping[str, int],
        default_limit: int,
        prefix_limits: Mapping[str, int] | None = None,
    ) -> None:
        self._default = RequestBodyLimitMiddleware(app, default_limit)
        self._by_path = {
            path.rstrip("/"): RequestBodyLimitMiddleware(app, limit)
            for path, limit in limits.items()
        }
        # /api/v1/notes/{id} のように、パスの一部が変わるものに使う。
        self._by_prefix = [
            (prefix.rstrip("/") + "/", RequestBodyLimitMiddleware(app, limit))
            for prefix, limit in (prefix_limits or {}).items()
        ]

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        app = self._default
        if scope["type"] == "http":
            path = scope["path"]
            app = self._by_path.get(path.rstrip("/"))
            if app is None:
                app = next((m for prefix, m in self._by_prefix if path.startswith(prefix)), None)
            app = app or self._default
        await app(scope, receive, send)
