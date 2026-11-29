from typing import Any

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.server.auth import AuthProvider
from fastmcp.server.middleware import AuthMiddleware

from app.core.container import Container
from app.domain.knowledge_hub.entities.note import Note
from app.domain.knowledge_hub.errors import NoteNotFoundError
from app.presentation.mcp.access import allow_emails


def _to_dict(note: Note) -> dict[str, Any]:
    return {
        "path": note.path,
        "title": note.title,
        "body": note.body,
        "tags": list(note.tags),
    }


def create_mcp_server(
    container: Container,
    auth: AuthProvider | None = None,
    allowed_emails: list[str] | None = None,
) -> FastMCP:
    middleware = [] if auth is None else [AuthMiddleware(auth=allow_emails(allowed_emails or []))]
    mcp = FastMCP("knowledge-hub", auth=auth, middleware=middleware)

    @mcp.tool(annotations={"readOnlyHint": True})
    def search_notes(query: str) -> list[dict[str, Any]]:
        """ナレッジハブのノートをキーワードで検索する。"""
        return [_to_dict(note) for note in container.search_notes.execute(query)]

    @mcp.tool(annotations={"readOnlyHint": True})
    def read_note(path: str) -> dict[str, Any]:
        """パスを指定してノートを1件取得する。"""
        try:
            return _to_dict(container.read_note.execute(path))
        except NoteNotFoundError as e:
            raise ToolError(str(e)) from e

    return mcp
