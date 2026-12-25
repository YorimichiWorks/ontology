from collections.abc import Awaitable, Callable

from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from presentation.http.auth import Forbidden, IdTokenAuthenticator, IdTokenUnavailable, Unauthorized
from presentation.http.auth_unavailable import auth_unavailable_response
from presentation.http.paths import ME_PATH


def create_me_handler(
    authenticator: IdTokenAuthenticator,
) -> Callable[[Request], Awaitable[Response]]:
    """ログインした利用者が使えるかを、frontend が確認するためのハンドラー。"""

    async def handler(request: Request) -> Response:
        try:
            email = await authenticator.authenticate(request.headers.get("authorization"))
        except IdTokenUnavailable as e:
            return auth_unavailable_response(e)
        except Forbidden:
            return JSONResponse({"message": "このアカウントは利用できません。"}, status_code=403)
        except Unauthorized:
            return JSONResponse(
                {"message": "認証に失敗しました。"},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
        return JSONResponse({"email": email})

    return handler


def register_me_route(mcp: FastMCP, authenticator: IdTokenAuthenticator) -> None:
    mcp.custom_route(ME_PATH, methods=["GET"])(create_me_handler(authenticator))
