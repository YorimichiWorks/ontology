from app.core.config import get_settings
from app.core.container import build_container
from app.presentation.mcp.server import create_mcp_server


def main() -> None:
    settings = get_settings()
    server = create_mcp_server(build_container())
    server.run(
        transport="http",
        host=settings.host,
        port=settings.port,
        path=settings.mcp_path,
    )


if __name__ == "__main__":
    main()
