from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated, Any

import structlog
import yaml
from fastapi import FastAPI
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.server.auth import AuthProvider
from fastmcp.server.middleware import AuthMiddleware
from pydantic import Field

from core.container import Container
from domain.knowledge_graph.entities.subgraph import Subgraph
from domain.knowledge_graph.errors import GraphUnavailableError, KnowledgeError
from domain.knowledge_graph.limits import (
    DEFAULT_LIST_LIMIT,
    MAX_KIND_LENGTH,
    MAX_LIST_LIMIT,
    MAX_LIST_OFFSET,
    MAX_SEARCH_NAME_LENGTH,
    MAX_TAG_LENGTH,
)
from presentation import knowledge_responses as dto
from presentation.mcp.access import allow_emails
from presentation.mcp.tool_logging import ToolLoggingMiddleware

logger = structlog.get_logger(__name__)

# 上限をツールのスキーマに載せ、呼び出し側が事前に分かるようにする。
_Kind = Annotated[str, Field(max_length=MAX_KIND_LENGTH)]
_Tag = Annotated[str, Field(max_length=MAX_TAG_LENGTH)]
_Limit = Annotated[int, Field(ge=1, le=MAX_LIST_LIMIT)]
_Offset = Annotated[int, Field(ge=0, le=MAX_LIST_OFFSET)]


@contextmanager
def _tool_errors() -> Iterator[None]:
    """業務上の失敗を、利用者に伝える ToolError に変換する。"""
    try:
        yield
    except KnowledgeError as e:
        raise ToolError(str(e)) from e
    except GraphUnavailableError as e:
        logger.error(
            "graph_access_failed", error_type=type(e).__name__, cause=type(e.__cause__).__name__
        )
        raise ToolError("ナレッジグラフに接続できません。時間をおいて再試行してください。") from e


def _to_dict(subgraph: Subgraph) -> dict[str, Any]:
    # properties はドメインが資料本文を除外した後の動的な公開マップ。
    return {
        "start_node_ids": list(subgraph.start_keys),
        "nodes": [
            {"id": node.key, "labels": list(node.labels), "properties": dict(node.properties)}
            for node in subgraph.nodes
        ],
        "relationships": [
            {
                "start_node_id": relationship.start_key,
                "type": relationship.type,
                "end_node_id": relationship.end_key,
                "properties": dict(relationship.properties),
            }
            for relationship in subgraph.relationships
        ],
        "truncated": subgraph.truncated,
    }


def create_mcp_server(
    app: FastAPI,
    container: Container,
    path: str = "/mcp",
    auth: AuthProvider | None = None,
    allowed_emails: list[str] | None = None,
    service_account_emails: list[str] | None = None,
) -> FastMCP:
    descriptions_path = Path(__file__).with_name("tool_descriptions.yaml")
    descriptions = yaml.safe_load(descriptions_path.read_text(encoding="utf-8"))

    # 認可の拒否も記録するため、ログの記録を認可より外側に置く。
    middleware = [ToolLoggingMiddleware()]
    if auth is not None:
        check = allow_emails(allowed_emails or [], service_account_emails or [])
        middleware.append(AuthMiddleware(auth=check))
    # 想定外の例外の内容は返さない。ToolError のメッセージはそのまま返る。
    mcp = app.mcp(
        path=path,
        name="knowledge-hub",
        version=None,
        auth=auth,
        middleware=middleware,
        mask_error_details=True,
    )

    @mcp.tool(description=descriptions["search_graph"], annotations={"readOnlyHint": True})
    def search_graph(
        name: Annotated[str, Field(max_length=MAX_SEARCH_NAME_LENGTH)],
    ) -> dict[str, Any]:
        with _tool_errors():
            return _to_dict(container.search_related_nodes.execute(name))

    @mcp.tool(description=descriptions["list_tags"], annotations={"readOnlyHint": True})
    def list_tags() -> dict[str, Any]:
        with _tool_errors():
            return dto.TagListResponse.model_validate(
                {"tags": container.list_tags.execute()}
            ).model_dump(mode="json")

    @mcp.tool(description=descriptions["list_notes"], annotations={"readOnlyHint": True})
    def list_notes(
        tag: _Tag | None = None,
        kind: _Kind | None = None,
        limit: _Limit = DEFAULT_LIST_LIMIT,
        offset: _Offset = 0,
    ) -> dict[str, Any]:
        with _tool_errors():
            notes = container.list_notes.execute(tag, kind, limit, offset)
        return dto.NoteListResponse.model_validate({"notes": notes}).model_dump(mode="json")

    @mcp.tool(description=descriptions["list_sources"], annotations={"readOnlyHint": True})
    def list_sources(
        kind: _Kind | None = None,
        limit: _Limit = DEFAULT_LIST_LIMIT,
        offset: _Offset = 0,
    ) -> dict[str, Any]:
        with _tool_errors():
            sources = container.list_sources.execute(kind, limit, offset)
        return dto.SourceListResponse.model_validate({"sources": sources}).model_dump(mode="json")

    return mcp
