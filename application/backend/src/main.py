import uvicorn
from fastapi import APIRouter, FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import PlainTextResponse

from core.auth import LOOPBACK_HOSTS, build_auth, build_id_token_authenticator
from core.config import Settings, get_settings
from core.container import (
    build_container,
    build_format_transcript,
    build_inspect_graph,
    build_markdown_conversion,
    build_neo4j_driver,
    build_transcribe_image,
)
from core.logging_config import configure_logging
from presentation.http.inspection import register_inspection_route
from presentation.http.knowledge import register_knowledge_errors, register_knowledge_routes
from presentation.http.markdown_conversion import MAX_BYTES, register_markdown_route
from presentation.http.me import register_me_route
from presentation.http.paths import (
    IMPORTS_PATH,
    MARKDOWN_CONVERSIONS_PATH,
    NOTES_PATH,
    SOURCES_PATH,
    TRANSCRIPT_FORMAT_PATH,
    TRANSCRIPTIONS_PATH,
)
from presentation.http.require_user import register_auth_errors
from presentation.http.security_headers import SecurityHeadersMiddleware
from presentation.http.transcription import register_transcription_routes
from presentation.http.validation import ErrorResponse, validation_error
from presentation.mcp.body_limit import BodyLimitMiddleware
from presentation.mcp.rate_limit import RateLimitMiddleware
from presentation.mcp.server import create_mcp_server


def build_http_middleware(settings: Settings, auth_enabled: bool) -> list[Middleware]:
    """HTTP のミドルウェアを、適用する順に並べて返す。"""
    middleware: list[Middleware] = [Middleware(SecurityHeadersMiddleware)]
    # プリフライト(OPTIONS)は認証を通らないため、認証より先に処理する。
    if settings.frontend_origin:
        middleware.append(
            Middleware(
                CORSMiddleware,
                allow_origins=[settings.frontend_origin],
                allow_methods=["GET", "POST", "PATCH", "DELETE"],
                allow_headers=["Authorization", "Content-Type"],
                expose_headers=["Retry-After"],
                max_age=600,
            )
        )
    # OAuth のエンドポイントは認証が有効な場合だけ公開される。
    # 制限を超えた接続元のボディを読まないよう、回数の制限を先に置く。
    if auth_enabled:
        middleware.append(
            Middleware(
                RateLimitMiddleware,
                limit=settings.auth_rate_limit_per_minute,
                register_limit=settings.auth_register_limit_per_minute,
            )
        )
    middleware.append(
        Middleware(
            BodyLimitMiddleware,
            limits={
                settings.mcp_path: settings.mcp_max_body_bytes,
                NOTES_PATH: settings.knowledge_max_body_bytes,
                SOURCES_PATH: settings.knowledge_max_body_bytes,
                IMPORTS_PATH: settings.knowledge_import_max_body_bytes,
                TRANSCRIPTIONS_PATH: settings.transcription_max_body_bytes,
                MARKDOWN_CONVERSIONS_PATH: MAX_BYTES + 65536,
                TRANSCRIPT_FORMAT_PATH: settings.transcript_format_max_body_bytes,
            },
            default_limit=settings.http_max_body_bytes,
            prefix_limits={
                NOTES_PATH: settings.knowledge_max_body_bytes,
                SOURCES_PATH: settings.knowledge_max_body_bytes,
            },
        )
    )
    return middleware


def build_http_app(settings: Settings, auth_enabled: bool) -> FastAPI:
    local = settings.app_env == "local" and settings.host in LOOPBACK_HOSTS
    app = FastAPI(
        title="knowledge-hub",
        openapi_url="/openapi.json" if local else None,
        middleware=build_http_middleware(settings, auth_enabled),
    )

    # FastMCP の Starlette アプリと同じ形式で未登録パス・メソッドを返す。
    @app.exception_handler(404)
    @app.exception_handler(405)
    async def routing_error(request: Request, error: HTTPException) -> PlainTextResponse:
        return PlainTextResponse(error.detail, status_code=error.status_code, headers=error.headers)

    app.add_exception_handler(RequestValidationError, validation_error)
    register_auth_errors(app)
    register_knowledge_errors(app)
    return app


def create_app(settings: Settings) -> FastAPI:
    auth = build_auth(settings)
    driver = build_neo4j_driver(settings)
    container = build_container(driver, settings)
    app = build_http_app(settings, auth_enabled=auth is not None)
    create_mcp_server(
        app,
        container,
        path=settings.mcp_path,
        auth=auth,
        allowed_emails=settings.auth_allowed_emails,
        service_account_emails=settings.auth_service_account_emails,
    )
    router = APIRouter(
        responses={
            **{code: {"model": ErrorResponse} for code in (401, 403, 422, 503)},
            413: {
                "description": "Content Too Large",
                "content": {"text/plain": {"schema": {"type": "string"}}},
            },
        }
    )
    authenticator = build_id_token_authenticator(settings)
    register_me_route(router, authenticator)
    register_markdown_route(router, authenticator, build_markdown_conversion(settings))
    register_knowledge_routes(router, authenticator, container)
    register_transcription_routes(
        router,
        authenticator,
        build_transcribe_image(settings),
        build_format_transcript(settings),
    )
    register_inspection_route(router, authenticator, build_inspect_graph(driver, settings))
    app.include_router(router)
    return app


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port, log_config=None)


if __name__ == "__main__":
    main()
