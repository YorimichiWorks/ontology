from typing import Any

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

from app.core.container import Container
from app.domain.knowledge_hub.entities.note import Note
from app.domain.knowledge_hub.errors import NoteNotFoundError


def _to_dict(note: Note) -> dict[str, Any]:
    return {
        "path": note.path,
        "title": note.title,
        "body": note.body,
        "tags": list(note.tags),
    }


def create_mcp_server(container: Container) -> FastMCP:
    mcp = FastMCP("knowledge-hub")

    @mcp.tool
    def search_notes(query: str) -> list[dict[str, Any]]:
        """ナレッジハブのノートをキーワードで検索する。"""
        return [_to_dict(note) for note in container.search_notes.execute(query)]

    @mcp.tool
    def read_note(path: str) -> dict[str, Any]:
        """パスを指定してノートを1件取得する。"""
        try:
            return _to_dict(container.read_note.execute(path))
        except NoteNotFoundError as e:
            raise ToolError(str(e)) from e

    return mcp
