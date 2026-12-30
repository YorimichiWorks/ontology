from collections.abc import Awaitable, Callable

import structlog
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from presentation.http.auth import Forbidden, IdTokenAuthenticator, IdTokenUnavailable, Unauthorized

logger = structlog.get_logger(__name__)


def auth_unavailable_response(error: IdTokenUnavailable) -> JSONResponse:
    """ID トークンを検証できないことを記録し、503 の応答を返す。"""
    logger.warning("id_token_verification_unavailable", cause=type(error.__cause__).__name__)
    return JSONResponse(
        {"message": "認証を確認できませんでした。時間をおいて再試行してください。"},
        status_code=503,
    )


def require_user(
    authenticator: IdTokenAuthenticator,
    handler: Callable[[Request, str], Awaitable[Response]],
) -> Callable[[Request], Awaitable[Response]]:
    """認証と認可に成功した場合だけハンドラーにリクエストとメールを渡す。"""

    async def authenticated(request: Request) -> Response:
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
        return await handler(request, email)

    return authenticated
