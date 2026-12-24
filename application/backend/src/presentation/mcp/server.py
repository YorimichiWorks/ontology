from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Any

import structlog
import yaml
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
    GraphUnavailableError,
    InvalidKnowledgeError,
    InvalidSearchError,
    KnowledgeNotFoundError,
    SourceReferencedError,
    TagReferencedError,
)
from domain.knowledge_graph.limits import (
    DEFAULT_LIST_LIMIT,
    MAX_ID_LENGTH,
    MAX_KIND_LENGTH,
    MAX_LIST_LIMIT,
    MAX_LIST_OFFSET,
    MAX_LOCATION_LENGTH,
    MAX_NOTE_BODY_LENGTH,
    MAX_REFERENCES,
    MAX_RELATED_NOTES,
    MAX_SEARCH_NAME_LENGTH,
    MAX_SUMMARY_LENGTH,
    MAX_TAG_LENGTH,
    MAX_TAGS,
    MAX_TITLE_LENGTH,
    MAX_URL_LENGTH,
)
from presentation.mcp.access import allow_emails
from presentation.mcp.tool_logging import ToolLoggingMiddleware

logger = structlog.get_logger(__name__)

_ADD_ANNOTATIONS = {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False}
_EDIT_ANNOTATIONS = {"readOnlyHint": False, "destructiveHint": True, "idempotentHint": True}


# 上限をツールのスキーマに載せ、呼び出し側が事前に分かるようにする。
_Id = Annotated[str, Field(max_length=MAX_ID_LENGTH)]
_Title = Annotated[str, Field(max_length=MAX_TITLE_LENGTH)]
_Kind = Annotated[str, Field(max_length=MAX_KIND_LENGTH)]
_Summary = Annotated[str, Field(max_length=MAX_SUMMARY_LENGTH)]
_Tag = Annotated[str, Field(max_length=MAX_TAG_LENGTH)]
_Limit = Annotated[int, Field(ge=1, le=MAX_LIST_LIMIT)]
_Offset = Annotated[int, Field(ge=0, le=MAX_LIST_OFFSET)]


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
        TagReferencedError,
    ) as e:
        raise ToolError(str(e)) from e
    except DuplicateKnowledgeError as e:
        raise ToolError(
            f"同じタイトルがすでに登録されているため追加しませんでした。既存の ID: {e.existing_id}"
        ) from e
    except GraphUnavailableError as e:
        logger.exception("graph_access_failed", error_type=type(e.__cause__ or e).__name__)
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
    mcp = FastMCP("knowledge-hub", auth=auth, middleware=middleware, mask_error_details=True)

    @mcp.tool(description=descriptions["search_graph"], annotations={"readOnlyHint": True})
    def search_graph(
        name: Annotated[str, Field(max_length=MAX_SEARCH_NAME_LENGTH)],
    ) -> dict[str, Any]:
        with _tool_errors():
            return _to_dict(container.search_related_nodes.execute(name))

    @mcp.tool(description=descriptions["list_tags"], annotations={"readOnlyHint": True})
    def list_tags() -> dict[str, Any]:
        with _tool_errors():
            return {"tags": [asdict(tag) for tag in container.list_tags.execute()]}

    @mcp.tool(description=descriptions["list_notes"], annotations={"readOnlyHint": True})
    def list_notes(
        tag: _Tag | None = None,
        kind: _Kind | None = None,
        limit: _Limit = DEFAULT_LIST_LIMIT,
        offset: _Offset = 0,
    ) -> dict[str, Any]:
        with _tool_errors():
            notes = container.list_notes.execute(tag, kind, limit, offset)
        return {"notes": [asdict(note) for note in notes]}

    @mcp.tool(description=descriptions["list_sources"], annotations={"readOnlyHint": True})
    def list_sources(
        kind: _Kind | None = None,
        limit: _Limit = DEFAULT_LIST_LIMIT,
        offset: _Offset = 0,
    ) -> dict[str, Any]:
        with _tool_errors():
            sources = container.list_sources.execute(kind, limit, offset)
        return {"sources": [asdict(source) for source in sources]}

    @mcp.tool(description=descriptions["add_source"], annotations=_ADD_ANNOTATIONS)
    def add_source(
        title: _Title,
        kind: _Kind,
        url: Annotated[str, Field(max_length=MAX_URL_LENGTH)] | None = None,
        summary: _Summary | None = None,
    ) -> dict[str, str]:
        with _tool_errors():
            return {"id": container.create_source.execute(title, kind, url, summary)}

    @mcp.tool(description=descriptions["add_note"], annotations=_ADD_ANNOTATIONS)
    def add_note(
        title: _Title,
        kind: _Kind,
        body: Annotated[str, Field(max_length=MAX_NOTE_BODY_LENGTH)],
        references: Annotated[list[ReferenceInput], Field(max_length=MAX_REFERENCES)] | None = None,
        tags: Annotated[list[_Tag], Field(max_length=MAX_TAGS)] | None = None,
        related_notes: Annotated[list[_Id], Field(max_length=MAX_RELATED_NOTES)] | None = None,
    ) -> dict[str, str]:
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

    @mcp.tool(description=descriptions["update_note"], annotations=_EDIT_ANNOTATIONS)
    def update_note(
        id: _Id,
        title: _Title | None = None,
        kind: _Kind | None = None,
        body: Annotated[str, Field(max_length=MAX_NOTE_BODY_LENGTH)] | None = None,
        references: Annotated[list[ReferenceInput], Field(max_length=MAX_REFERENCES)] | None = None,
        tags: Annotated[list[_Tag], Field(max_length=MAX_TAGS)] | None = None,
        related_notes: Annotated[list[_Id], Field(max_length=MAX_RELATED_NOTES)] | None = None,
        add_references: Annotated[list[ReferenceInput], Field(max_length=MAX_REFERENCES)]
        | None = None,
        remove_references: Annotated[list[_Id], Field(max_length=MAX_REFERENCES)] | None = None,
        add_tags: Annotated[list[_Tag], Field(max_length=MAX_TAGS)] | None = None,
        remove_tags: Annotated[list[_Tag], Field(max_length=MAX_TAGS)] | None = None,
        add_related_notes: Annotated[list[_Id], Field(max_length=MAX_RELATED_NOTES)] | None = None,
        remove_related_notes: Annotated[list[_Id], Field(max_length=MAX_RELATED_NOTES)]
        | None = None,
    ) -> dict[str, str]:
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
                add_references=[Reference(i.source_id, i.location) for i in add_references or []],
                remove_references=remove_references or [],
                add_tags=add_tags or [],
                remove_tags=remove_tags or [],
                add_related_notes=add_related_notes or [],
                remove_related_notes=remove_related_notes or [],
            )
        return {"id": id, "status": "updated"}

    @mcp.tool(description=descriptions["update_source"], annotations=_EDIT_ANNOTATIONS)
    def update_source(
        id: _Id,
        title: _Title | None = None,
        kind: _Kind | None = None,
        url: Annotated[str, Field(max_length=MAX_URL_LENGTH)] | None = None,
        summary: _Summary | None = None,
    ) -> dict[str, str]:
        with _tool_errors():
            container.update_source.execute(id, title, kind, url, summary)
        return {"id": id, "status": "updated"}

    @mcp.tool(description=descriptions["delete_note"], annotations=_EDIT_ANNOTATIONS)
    def delete_note(id: _Id) -> dict[str, str]:
        with _tool_errors():
            container.delete_note.execute(id)
        return {"id": id, "status": "deleted"}

    @mcp.tool(description=descriptions["delete_source"], annotations=_EDIT_ANNOTATIONS)
    def delete_source(id: _Id, force: bool = False) -> dict[str, str]:
        with _tool_errors():
            container.delete_source.execute(id, force)
        return {"id": id, "status": "deleted"}

    @mcp.tool(description=descriptions["delete_tag"], annotations=_EDIT_ANNOTATIONS)
    def delete_tag(name: _Tag, force: bool = False) -> dict[str, str]:
        with _tool_errors():
            container.delete_tag.execute(name, force)
        return {"name": name.strip(), "status": "deleted"}

    return mcp
