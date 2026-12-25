import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import asdict
from typing import Any

import structlog
from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from core.container import Container
from domain.knowledge_graph.entities.note import NoteUpdate
from domain.knowledge_graph.entities.subgraph import Subgraph
from domain.knowledge_graph.errors import (
    ConflictError,
    GraphUnavailableError,
    InvalidInputError,
    KnowledgeNotFoundError,
)
from domain.knowledge_graph.limits import DEFAULT_LIST_LIMIT
from presentation.http.auth import Forbidden, IdTokenAuthenticator, IdTokenUnavailable, Unauthorized
from presentation.http.auth_unavailable import auth_unavailable_response
from presentation.http.knowledge_schemas import (
    NotePatch,
    RequestInvalid,
    SourcePatch,
    parse_body,
)
from presentation.http.paths import (
    NOTES_PATH,
    SEARCH_PATH,
    SOURCES_PATH,
    TAGS_PATH,
)
from presentation.references import to_references

logger = structlog.get_logger(__name__)

_Call = Callable[[Request], Awaitable[dict[str, Any]]]

# 業務上の失敗を、HTTP のステータスに対応させる。
_STATUS_BY_ERROR: tuple[tuple[type[Exception], int], ...] = (
    (RequestInvalid, 422),
    (InvalidInputError, 422),
    (KnowledgeNotFoundError, 404),
    (ConflictError, 409),
)


def _error(status: int, message: str, headers: dict[str, str] | None = None) -> JSONResponse:
    return JSONResponse({"message": message}, status_code=status, headers=headers)


def _authenticated(authenticator: IdTokenAuthenticator, call: _Call) -> Callable:
    """認証し、call の結果を JSON で返す。業務上の失敗はステータスに変換する。"""

    async def handler(request: Request) -> Response:
        try:
            await authenticator.authenticate(request.headers.get("authorization"))
        except IdTokenUnavailable as e:
            return auth_unavailable_response(e)
        except Forbidden:
            return _error(403, "このアカウントは利用できません。")
        except Unauthorized:
            return _error(401, "認証に失敗しました。", {"WWW-Authenticate": "Bearer"})
        try:
            return JSONResponse(await call(request))
        except GraphUnavailableError as e:
            # 原因の詳細には接続先が含まれ得るため、型名だけを残す。
            logger.warning(
                "knowledge_request_failed", error=type(e).__name__, cause=type(e.__cause__).__name__
            )
            return _error(503, "ナレッジグラフに接続できません。時間をおいて再試行してください。")
        except Exception as e:
            for error_type, status in _STATUS_BY_ERROR:
                if isinstance(e, error_type):
                    return _error(status, str(e))
            raise

    return handler


async def _json_body(request: Request) -> Any:
    try:
        return await request.json()
    except ValueError:
        raise RequestInvalid("リクエストの本文が JSON ではありません。") from None


def _int_param(request: Request, name: str, default: int) -> int:
    value = request.query_params.get(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        raise RequestInvalid(f"{name} は整数で指定してください。") from None


def _bool_param(request: Request, name: str) -> bool:
    return request.query_params.get(name) == "true"


def _search_results(subgraph: Subgraph) -> dict[str, Any]:
    """起点ノードだけを、順位順の一覧にする。周辺ノードは詳細の関連で辿る。"""
    by_key = {node.key: node for node in subgraph.nodes}
    results = []
    for key in subgraph.start_keys:
        node = by_key[key]
        label = next((x for x in node.labels if x in ("Note", "Source", "Tag")), None)
        if label is None:
            continue
        properties = node.properties
        results.append(
            {
                "type": label.lower(),
                # タグは名前で識別する。
                "id": properties["name"] if label == "Tag" else properties["id"],
                "title": properties["name"],
                "kind": properties.get("kind"),
            }
        )
    return {"results": results, "truncated": subgraph.truncated}


def register_knowledge_routes(
    mcp: FastMCP, authenticator: IdTokenAuthenticator, container: Container
) -> None:
    def route(path: str, method: str, call: _Call) -> None:
        mcp.custom_route(path, methods=[method])(_authenticated(authenticator, call))

    async def list_notes(request: Request) -> dict[str, Any]:
        notes = await asyncio.to_thread(
            container.list_notes.execute,
            request.query_params.get("tag"),
            request.query_params.get("kind"),
            _int_param(request, "limit", DEFAULT_LIST_LIMIT),
            _int_param(request, "offset", 0),
        )
        return {"notes": [asdict(note) for note in notes]}

    async def list_sources(request: Request) -> dict[str, Any]:
        sources = await asyncio.to_thread(
            container.list_sources.execute,
            request.query_params.get("kind"),
            _int_param(request, "limit", DEFAULT_LIST_LIMIT),
            _int_param(request, "offset", 0),
        )
        return {"sources": [asdict(source) for source in sources]}

    async def list_tags(request: Request) -> dict[str, Any]:
        tags = await asyncio.to_thread(container.list_tags.execute)
        return {"tags": [asdict(tag) for tag in tags]}

    async def get_note(request: Request) -> dict[str, Any]:
        note = await asyncio.to_thread(container.get_note.execute, request.path_params["id"])
        return asdict(note)

    async def get_source(request: Request) -> dict[str, Any]:
        source = await asyncio.to_thread(container.get_source.execute, request.path_params["id"])
        return asdict(source)

    async def update_note(request: Request) -> dict[str, Any]:
        id = request.path_params["id"]
        patch = parse_body(NotePatch, await _json_body(request))
        update = NoteUpdate(
            title=patch.title,
            kind=patch.kind,
            body=patch.body,
            references=to_references(patch.references),
            tags=patch.tags,
            related_notes=patch.related_notes,
            add_references=to_references(patch.add_references),
            remove_references=patch.remove_references,
            add_tags=patch.add_tags,
            remove_tags=patch.remove_tags,
            add_related_notes=patch.add_related_notes,
            remove_related_notes=patch.remove_related_notes,
        )
        await asyncio.to_thread(container.update_note.execute, id, update)
        return await get_note(request)

    async def update_source(request: Request) -> dict[str, Any]:
        id = request.path_params["id"]
        patch = parse_body(SourcePatch, await _json_body(request))
        await asyncio.to_thread(
            container.update_source.execute, id, patch.title, patch.kind, patch.url, patch.summary
        )
        return await get_source(request)

    async def delete_tag(request: Request) -> dict[str, Any]:
        name = request.path_params["name"]
        force = _bool_param(request, "force")
        await asyncio.to_thread(container.delete_tag.execute, name, force)
        return {"name": name.strip(), "status": "deleted"}

    async def search(request: Request) -> dict[str, Any]:
        subgraph = await asyncio.to_thread(
            container.search_related_nodes.execute, request.query_params.get("q", "")
        )
        return _search_results(subgraph)

    route(NOTES_PATH, "GET", list_notes)
    route(f"{NOTES_PATH}/{{id:path}}", "GET", get_note)
    route(f"{NOTES_PATH}/{{id:path}}", "PATCH", update_note)
    route(SOURCES_PATH, "GET", list_sources)
    route(f"{SOURCES_PATH}/{{id:path}}", "GET", get_source)
    route(f"{SOURCES_PATH}/{{id:path}}", "PATCH", update_source)
    route(TAGS_PATH, "GET", list_tags)
    route(f"{TAGS_PATH}/{{name:path}}", "DELETE", delete_tag)
    route(SEARCH_PATH, "GET", search)
