from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware

from core.auth import build_auth, build_id_token_authenticator
from core.config import Settings, get_settings
from core.container import (
    build_container,
    build_format_transcript,
    build_inspect_graph,
    build_neo4j_driver,
    build_transcribe_image,
)
from core.logging_config import configure_logging
from infrastructure.gemini_reviser import GeminiReviser
from presentation.http.inspection import register_inspection_route
from presentation.http.knowledge import register_knowledge_routes
from presentation.http.me import register_me_route
from presentation.http.paths import (
    NOTES_PATH,
    SOURCES_PATH,
    TRANSCRIPT_FORMAT_PATH,
    TRANSCRIPTIONS_PATH,
)
from presentation.http.revision import register_revision_route
from presentation.http.security_headers import SecurityHeadersMiddleware
from presentation.http.transcription import register_transcription_routes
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
                TRANSCRIPTIONS_PATH: settings.transcription_max_body_bytes,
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


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    auth = build_auth(settings)
    container = build_container(settings)
    server = create_mcp_server(
        container,
        auth=auth,
        allowed_emails=settings.auth_allowed_emails,
        service_account_emails=settings.auth_service_account_emails,
    )
    # 認証は FastMCP の外にあるため、ルートの中で ID トークンを検証する。
    authenticator = build_id_token_authenticator(settings)
    register_me_route(server, authenticator)
    key = settings.gemini_api_key
    reviser = GeminiReviser(key.get_secret_value(), settings.revision_model) if key else None
    register_revision_route(server, authenticator, reviser)
    register_knowledge_routes(server, authenticator, container)
    register_transcription_routes(
        server,
        authenticator,
        build_transcribe_image(settings),
        build_format_transcript(settings),
    )
    register_inspection_route(
        server, authenticator, build_inspect_graph(build_neo4j_driver(settings), settings)
    )
    server.run(
        transport="http",
        host=settings.host,
        port=settings.port,
        path=settings.mcp_path,
        stateless_http=True,
        # バナーと uvicorn 独自の形式を出さず、JSON にそろえる。
        show_banner=False,
        uvicorn_config={"log_config": None},
        middleware=build_http_middleware(settings, auth_enabled=auth is not None),
    )


if __name__ == "__main__":
    main()
