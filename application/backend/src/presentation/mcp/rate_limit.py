import math
import time
from collections import deque
from collections.abc import Callable

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

# 認証前に呼び出せて、保存や外部通信が発生する OAuth のエンドポイント。
_LIMITED_PATHS = frozenset({"/register", "/authorize", "/token"})
_WINDOW_SECONDS = 60


class RateLimitMiddleware:
    """OAuth のエンドポイントへのリクエスト数を、接続元 IP ごとに制限する。

    回数はプロセスのメモリに持つため、インスタンスが1つの構成を前提とする。
    """

    def __init__(
        self,
        app: ASGIApp,
        limit: int,
        max_clients: int = 10_000,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._app = app
        self._limit = limit
        self._max_clients = max_clients
        self._clock = clock
        self._requests: dict[str, deque[float]] = {}
        self._next_sweep = 0.0

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["path"].rstrip("/") in _LIMITED_PATHS:
            retry_after = self._acquire(_client_ip(scope))
            if retry_after is not None:
                response = JSONResponse(
                    {"error": "too_many_requests"},
                    status_code=429,
                    headers={"Retry-After": str(retry_after)},
                )
                await response(scope, receive, send)
                return
        await self._app(scope, receive, send)

    def _acquire(self, client: str) -> int | None:
        """1回分を記録する。上限を超える場合は記録せず、待つ秒数を返す。"""
        now = self._clock()
        expired = now - _WINDOW_SECONDS
        if now >= self._next_sweep:
            self._requests = {k: v for k, v in self._requests.items() if v[-1] > expired}
            self._next_sweep = now + _WINDOW_SECONDS

        times = self._requests.get(client)
        if times is None:
            # 接続元を変えながらの大量アクセスでメモリが増え続けないようにする。
            if len(self._requests) >= self._max_clients:
                del self._requests[next(iter(self._requests))]
            self._requests[client] = deque([now])
            return None

        while times and times[0] <= expired:
            times.popleft()
        if len(times) >= self._limit:
            return math.ceil(times[0] - expired)
        times.append(now)
        return None


def _client_ip(scope: Scope) -> str:
    """Cloud Run が X-Forwarded-For の末尾に追加した接続元 IP を返す。

    末尾より前の値はクライアントが自由に指定できるため使わない。
    """
    forwarded = [value for name, value in scope["headers"] if name == b"x-forwarded-for"]
    if forwarded:
        return forwarded[-1].decode("latin-1").rsplit(",", 1)[-1].strip()
    client = scope.get("client")
    return client[0] if client else "unknown"
