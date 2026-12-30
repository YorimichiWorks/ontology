from collections.abc import Awaitable, Callable

from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from presentation.http.auth import IdTokenAuthenticator
from presentation.http.paths import ME_PATH
from presentation.http.require_user import require_user


def create_me_handler(
    authenticator: IdTokenAuthenticator,
) -> Callable[[Request], Awaitable[Response]]:
    """ログインした利用者が使えるかを、frontend が確認するためのハンドラー。"""

    async def handler(request: Request, email: str) -> Response:
        return JSONResponse({"email": email})

    return require_user(authenticator, handler)


def register_me_route(mcp: FastMCP, authenticator: IdTokenAuthenticator) -> None:
    mcp.custom_route(ME_PATH, methods=["GET"])(create_me_handler(authenticator))
