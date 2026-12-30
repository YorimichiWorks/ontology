from collections.abc import Awaitable, Callable
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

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


def user_api(authenticator: IdTokenAuthenticator) -> APIRouter:
    """FastAPI が本文を解析する前に認証する。HTTPBearer は OpenAPI にも残す。"""
    bearer = HTTPBearer(auto_error=False)
    authenticate = require_user(authenticator)

    class UserRoute(APIRoute):
        def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
            handle = super().get_route_handler()

            async def authenticated(request: Request) -> Response:
                await authenticate(await bearer(request))
                if self.body_field is None:
                    return await handle(request)
                # 既存の JSON API は Content-Type 未指定でも JSON を受け付ける。
                if request.headers.get("content-type") != "application/json":
                    headers = [
                        (k, v) for k, v in request.headers.raw if k.lower() != b"content-type"
                    ]
                    headers.append((b"content-type", b"application/json"))
                    request = Request({**request.scope, "headers": headers}, request.receive)
                try:
                    return await handle(request)
                except HTTPException as exc:
                    if exc.status_code == 400 and isinstance(
                        exc.__cause__, (ValueError, RecursionError)
                    ):
                        raise RequestValidationError([]) from None
                    raise

            return authenticated

    return APIRouter(route_class=UserRoute, dependencies=[Depends(bearer)])
