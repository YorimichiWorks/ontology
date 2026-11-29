import asyncio

from app.core.container import build_container
from app.presentation.mcp.server import create_mcp_server


def test_tools_are_marked_read_only():
    server = create_mcp_server(build_container())

    tools = asyncio.run(server.list_tools())

    hints = {tool.name: tool.annotations.read_only_hint for tool in tools}
    assert hints == {"search_notes": True, "read_note": True}
