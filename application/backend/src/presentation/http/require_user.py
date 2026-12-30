from collections.abc import Awaitable, Callable
from typing import Annotated

import structlog
from fastapi import Depends, FastAPI
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.requests import Request
from starlette.responses import JSONResponse

from presentation.http.auth import Forbidden, IdTokenAuthenticator, IdTokenUnavailable, Unauthorized

logger = structlog.get_logger(__name__)


def require_user(authenticator: IdTokenAuthenticator) -> Callable[..., Awaitable[str]]:
    # 認証失敗時は既存のメッセージと WWW-Authenticate を返す。
    bearer = HTTPBearer(auto_error=False)

    async def authenticate(
        token: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> str:
        authorization = f"Bearer {token.credentials}" if token else None
        return await authenticator.authenticate(authorization)

    return authenticate


def register_auth_errors(app: FastAPI) -> None:
    @app.exception_handler(IdTokenUnavailable)
    async def unavailable(request: Request, error: IdTokenUnavailable) -> JSONResponse:
        logger.warning("id_token_verification_unavailable", cause=type(error.__cause__).__name__)
        return JSONResponse(
            {"message": "認証を確認できませんでした。時間をおいて再試行してください。"},
            status_code=503,
        )

    @app.exception_handler(Forbidden)
    async def forbidden(request: Request, error: Forbidden) -> JSONResponse:
        return JSONResponse({"message": "このアカウントは利用できません。"}, status_code=403)

    @app.exception_handler(Unauthorized)
    async def unauthorized(request: Request, error: Unauthorized) -> JSONResponse:
        return JSONResponse(
            {"message": "認証に失敗しました。"},
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"},
        )
