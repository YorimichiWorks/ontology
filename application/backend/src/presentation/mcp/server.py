import logging
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.server.auth import AuthProvider
from fastmcp.server.middleware import AuthMiddleware
from pydantic import BaseModel

from core.container import Container
from domain.knowledge_graph.entities.note import Reference
from domain.knowledge_graph.entities.subgraph import Subgraph
from domain.knowledge_graph.errors import (
    DuplicateKnowledgeError,
    GraphUnavailableError,
    InvalidKnowledgeError,
    InvalidSearchError,
)
from presentation.mcp.access import allow_emails

logger = logging.getLogger(__name__)

_ADD_ANNOTATIONS = {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False}


class ReferenceInput(BaseModel):
    """ノートが参照する資料。source_id は資料の properties.id。"""

    source_id: str
    location: str | None = None


@contextmanager
def _tool_errors() -> Iterator[None]:
    """業務上の失敗を、利用者に伝える ToolError に変換する。"""
    try:
        yield
    except (InvalidSearchError, InvalidKnowledgeError) as e:
        raise ToolError(str(e)) from e
    except DuplicateKnowledgeError as e:
        raise ToolError(
            f"同じタイトルがすでに登録されているため追加しませんでした。既存の ID: {e.existing_id}"
        ) from e
    except GraphUnavailableError as e:
        logger.exception("Graph access failed")
        raise ToolError("ナレッジグラフに接続できません。時間をおいて再試行してください。") from e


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
        結果の id はグラフ内部の ID。資料とノートを指定するツールには properties.id を渡す。
        """
        with _tool_errors():
            return _to_dict(container.search_related_nodes.execute(name, hops))

    @mcp.tool(annotations=_ADD_ANNOTATIONS)
    def add_source(title: str, kind: str, body: str, url: str | None = None) -> dict[str, str]:
        """資料(Source)を1件追加し、採番した id を返す。

        kind は資料の種類(例: 本、Web記事)、body は資料の原文。
        同じタイトルの資料がある場合は追加せず、既存の id をエラーで知らせる。
        """
        with _tool_errors():
            return {"id": container.create_source.execute(title, kind, body, url)}

    @mcp.tool(annotations=_ADD_ANNOTATIONS)
    def add_note(
        title: str,
        kind: str,
        body: str,
        references: list[ReferenceInput] | None = None,
        tags: list[str] | None = None,
        related_notes: list[str] | None = None,
    ) -> dict[str, str]:
        """ノート(Note)を1件追加し、採番した id を返す。

        kind はノートの種類(例: 自分の考え、主張)。
        references の source_id と related_notes には、登録済みの資料・ノートの
        properties.id を指定する。存在しない id があるとノートは追加されない。
        tags はタグ名で指定し、未登録のタグは作成する。
        同じタイトルのノートがある場合は追加せず、既存の id をエラーで知らせる。
        """
        with _tool_errors():
            note_id = container.create_note.execute(
                title,
                kind,
                body,
                references=[Reference(item.source_id, item.location) for item in references or []],
                tags=tags or [],
                related_notes=related_notes or [],
            )
        return {"id": note_id}

    return mcp
