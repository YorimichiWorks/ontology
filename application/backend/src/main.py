from starlette.middleware import Middleware

from core.auth import build_auth
from core.config import get_settings
from core.container import build_container
from presentation.mcp.rate_limit import RateLimitMiddleware
from presentation.mcp.server import create_mcp_server


def main() -> None:
    settings = get_settings()
    auth = build_auth(settings)
    # OAuth のエンドポイントは認証が有効な場合だけ公開される。
    middleware = (
        []
        if auth is None
        else [Middleware(RateLimitMiddleware, limit=settings.auth_rate_limit_per_minute)]
    )
    server = create_mcp_server(
        build_container(settings),
        auth=auth,
        allowed_emails=settings.auth_allowed_emails,
    )
    server.run(
        transport="http",
        host=settings.host,
        port=settings.port,
        path=settings.mcp_path,
        stateless_http=True,
        middleware=middleware,
    )


if __name__ == "__main__":
    main()
