from core.auth import build_auth
from core.config import get_settings
from core.container import build_container
from presentation.mcp.server import create_mcp_server


def main() -> None:
    settings = get_settings()
    server = create_mcp_server(
        build_container(settings),
        auth=build_auth(settings),
        allowed_emails=settings.auth_allowed_emails,
    )
    server.run(
        transport="http",
        host=settings.host,
        port=settings.port,
        path=settings.mcp_path,
        stateless_http=True,
    )


if __name__ == "__main__":
    main()
