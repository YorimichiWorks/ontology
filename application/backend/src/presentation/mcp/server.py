import logging
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated, Any

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.server.auth import AuthProvider
from fastmcp.server.middleware import AuthMiddleware
from pydantic import BaseModel, Field

from core.container import Container
from domain.knowledge_graph.entities.note import Reference
from domain.knowledge_graph.entities.subgraph import Subgraph
from domain.knowledge_graph.errors import (
    DuplicateKnowledgeError,
    EmbeddingUnavailableError,
    GraphUnavailableError,
    InvalidKnowledgeError,
    InvalidSearchError,
    KnowledgeNotFoundError,
    SourceReferencedError,
)
from domain.knowledge_graph.limits import (
    MAX_ID_LENGTH,
    MAX_KIND_LENGTH,
    MAX_LOCATION_LENGTH,
    MAX_NOTE_BODY_LENGTH,
    MAX_REFERENCES,
    MAX_RELATED_NOTES,
    MAX_SEARCH_NAME_LENGTH,
    MAX_SOURCE_BODY_LENGTH,
    MAX_SUMMARY_LENGTH,
    MAX_TAG_LENGTH,
    MAX_TAGS,
    MAX_TITLE_LENGTH,
    MAX_URL_LENGTH,
)
from presentation.mcp.access import allow_emails

logger = logging.getLogger(__name__)

_ADD_ANNOTATIONS = {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False}
_EDIT_ANNOTATIONS = {"readOnlyHint": False, "destructiveHint": True, "idempotentHint": True}


# 上限をツールのスキーマに載せ、呼び出し側が事前に分かるようにする。
_Id = Annotated[str, Field(max_length=MAX_ID_LENGTH)]
_Title = Annotated[str, Field(max_length=MAX_TITLE_LENGTH)]
_Kind = Annotated[str, Field(max_length=MAX_KIND_LENGTH)]
_Summary = Annotated[str, Field(max_length=MAX_SUMMARY_LENGTH)]
_Tag = Annotated[str, Field(max_length=MAX_TAG_LENGTH)]


class ReferenceInput(BaseModel):
    """ノートが参照する資料。source_id は資料の properties.id。"""

    source_id: _Id
    location: Annotated[str, Field(max_length=MAX_LOCATION_LENGTH)] | None = None


@contextmanager
def _tool_errors() -> Iterator[None]:
    """業務上の失敗を、利用者に伝える ToolError に変換する。"""
    try:
        yield
    except (
        InvalidSearchError,
        InvalidKnowledgeError,
        KnowledgeNotFoundError,
        SourceReferencedError,
    ) as e:
        raise ToolError(str(e)) from e
    except DuplicateKnowledgeError as e:
        raise ToolError(
            f"同じタイトルがすでに登録されているため追加しませんでした。既存の ID: {e.existing_id}"
        ) from e
    except EmbeddingUnavailableError as e:
        logger.exception("Embedding search failed")
        raise ToolError("検索用の埋め込みを取得できません。時間をおいて再試行してください。") from e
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
    # 想定外の例外の内容は返さない。ToolError のメッセージはそのまま返る。
    mcp = FastMCP("knowledge-hub", auth=auth, middleware=middleware, mask_error_details=True)

    @mcp.tool(annotations={"readOnlyHint": True})
    def search_graph(
        name: Annotated[str, Field(max_length=MAX_SEARCH_NAME_LENGTH)], hops: int = 1
    ) -> dict[str, Any]:
        """名前で検索したノードと、そこから hops ホップ以内の関連ノードを取得する。

        対象は資料(Source)、ノート(Note)、タグ(Tag)。hops は 1〜3。
        資料の原文は結果に含まない。truncated が true の場合は件数の上限で打ち切られている。
        結果の id はグラフ内部の ID。資料とノートを指定するツールには properties.id を渡す。
        """
        with _tool_errors():
            return _to_dict(container.search_related_nodes.execute(name, hops))

    @mcp.tool(annotations=_ADD_ANNOTATIONS)
    def add_source(
        title: _Title,
        kind: _Kind,
        body: Annotated[str, Field(max_length=MAX_SOURCE_BODY_LENGTH)],
        url: Annotated[str, Field(max_length=MAX_URL_LENGTH)] | None = None,
        summary: _Summary | None = None,
    ) -> dict[str, str]:
        """資料(Source)を1件追加し、採番した id を返す。

        kind は資料の種類(例: 本、Web記事)、body は資料の原文。
        summary は資料の概要(任意)。
        同じタイトルの資料がある場合は追加せず、既存の id をエラーで知らせる。
        """
        with _tool_errors():
            return {"id": container.create_source.execute(title, kind, body, url, summary)}

    @mcp.tool(annotations=_ADD_ANNOTATIONS)
    def add_note(
        title: _Title,
        kind: _Kind,
        body: Annotated[str, Field(max_length=MAX_NOTE_BODY_LENGTH)],
        references: Annotated[list[ReferenceInput], Field(max_length=MAX_REFERENCES)] | None = None,
        tags: Annotated[list[_Tag], Field(max_length=MAX_TAGS)] | None = None,
        related_notes: Annotated[list[_Id], Field(max_length=MAX_RELATED_NOTES)] | None = None,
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

    @mcp.tool(annotations=_EDIT_ANNOTATIONS)
    def update_note(
        id: _Id,
        title: _Title | None = None,
        kind: _Kind | None = None,
        body: Annotated[str, Field(max_length=MAX_NOTE_BODY_LENGTH)] | None = None,
        references: Annotated[list[ReferenceInput], Field(max_length=MAX_REFERENCES)] | None = None,
        tags: Annotated[list[_Tag], Field(max_length=MAX_TAGS)] | None = None,
        related_notes: Annotated[list[_Id], Field(max_length=MAX_RELATED_NOTES)] | None = None,
    ) -> dict[str, str]:
        """ノート(Note)の properties.id を指定し、指定した項目を更新する。

        references / tags / related_notes は、指定した項目を渡した一覧で置き換える。
        省略した項目は変更しない。空リストを指定すると、その項目をすべて削除する。
        references の source_id と related_notes には、登録済みの資料・ノートの
        properties.id を指定する。存在しない id があると何も更新しない。
        tags はタグ名で指定し、未登録のタグは作成する。
        """
        with _tool_errors():
            container.update_note.execute(
                id,
                title,
                kind,
                body,
                references=(
                    None
                    if references is None
                    else [Reference(item.source_id, item.location) for item in references]
                ),
                tags=tags,
                related_notes=related_notes,
            )
        return {"id": id, "status": "updated"}

    @mcp.tool(annotations=_EDIT_ANNOTATIONS)
    def update_source(
        id: _Id,
        title: _Title | None = None,
        kind: _Kind | None = None,
        body: Annotated[str, Field(max_length=MAX_SOURCE_BODY_LENGTH)] | None = None,
        url: Annotated[str, Field(max_length=MAX_URL_LENGTH)] | None = None,
        summary: _Summary | None = None,
    ) -> dict[str, str]:
        """資料(Source)の properties.id を指定し、指定した項目を更新する。

        URL や概要(summary)を削除する場合は空文字列を指定する。
        """
        with _tool_errors():
            container.update_source.execute(id, title, kind, body, url, summary)
        return {"id": id, "status": "updated"}

    @mcp.tool(annotations=_EDIT_ANNOTATIONS)
    def delete_note(id: _Id) -> dict[str, str]:
        """ノート(Note)の properties.id を指定し、接続するリレーションとともに削除する。"""
        with _tool_errors():
            container.delete_note.execute(id)
        return {"id": id, "status": "deleted"}

    @mcp.tool(annotations=_EDIT_ANNOTATIONS)
    def delete_source(id: _Id, force: bool = False) -> dict[str, str]:
        """資料(Source)の properties.id を指定し、接続するリレーションとともに削除する。

        ノートから参照されている資料を削除する場合は force=true を指定する。
        """
        with _tool_errors():
            container.delete_source.execute(id, force)
        return {"id": id, "status": "deleted"}

    return mcp
