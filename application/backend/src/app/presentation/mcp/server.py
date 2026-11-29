import logging
from typing import Any

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.server.auth import AuthProvider
from fastmcp.server.middleware import AuthMiddleware

from app.core.container import Container
from app.domain.knowledge_graph.entities.subgraph import Subgraph
from app.domain.knowledge_graph.errors import GraphUnavailableError, InvalidSearchError
from app.presentation.mcp.access import allow_emails

logger = logging.getLogger(__name__)


def _to_dict(subgraph: Subgraph) -> dict[str, Any]:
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
    container: Container,
    auth: AuthProvider | None = None,
    allowed_emails: list[str] | None = None,
) -> FastMCP:
    middleware = [] if auth is None else [AuthMiddleware(auth=allow_emails(allowed_emails or []))]
    mcp = FastMCP("knowledge-hub", auth=auth, middleware=middleware)

    @mcp.tool(annotations={"readOnlyHint": True})
    def search_graph(name: str, hops: int = 1) -> dict[str, Any]:
        """名前が部分一致するノードと、そこから hops ホップ以内の関連ノードを取得する。

        対象は資料(Source)、ノート(Note)、タグ(Tag)。hops は 1〜3。
        資料の原文は結果に含まない。truncated が true の場合は件数の上限で打ち切られている。
        """
        try:
            return _to_dict(container.search_related_nodes.execute(name, hops))
        except InvalidSearchError as e:
            raise ToolError(str(e)) from e
        except GraphUnavailableError as e:
            logger.exception("Graph search failed")
            raise ToolError(
                "ナレッジグラフに接続できません。時間をおいて再試行してください。"
            ) from e

    return mcp
