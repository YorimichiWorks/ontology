import os
from urllib.parse import urlsplit

from dotenv import load_dotenv

load_dotenv()


def required(key: str) -> str:
    value = os.getenv(key, "").strip()
    if not value:
        raise RuntimeError(f"{key} is required")
    return value


def mcp_connection() -> tuple[str, dict[str, str]]:
    url = os.getenv("MCP_URL", "http://127.0.0.1:8000/mcp")
    parsed = urlsplit(url)
    local = parsed.hostname in {"localhost", "127.0.0.1", "::1"}
    if not parsed.hostname or not (
        parsed.scheme == "https" or (local and parsed.scheme == "http")
    ):
        raise ValueError("MCP_URL requires HTTPS outside localhost")
    token = (
        os.getenv("MCP_ACCESS_TOKEN", "").strip()
        if local
        else required("MCP_ACCESS_TOKEN")
    )
    return url, {"Authorization": f"Bearer {token}"} if token else {}
