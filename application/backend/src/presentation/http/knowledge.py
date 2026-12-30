import asyncio
from collections.abc import Sequence
from typing import Annotated

import structlog
from fastapi import APIRouter, FastAPI, Query
from pydantic import BeforeValidator
from starlette.requests import Request
from starlette.responses import JSONResponse

from core.container import Container
from domain.knowledge_graph.entities.note import NoteUpdate, Reference
from domain.knowledge_graph.entities.subgraph import Subgraph
from domain.knowledge_graph.errors import (
    ConflictError,
    GraphUnavailableError,
    InvalidInputError,
    KnowledgeNotFoundError,
)
from domain.knowledge_graph.limits import (
    DEFAULT_LIST_LIMIT,
    MAX_KIND_LENGTH,
    MAX_LIST_LIMIT,
    MAX_LIST_OFFSET,
    MAX_SEARCH_NAME_LENGTH,
    MAX_TAG_LENGTH,
)
from domain.knowledge_graph.use_cases.create_knowledge_batch import (
    BatchNote,
    BatchReference,
    BatchSource,
)
from presentation import knowledge_responses as dto
from presentation.http.auth import IdTokenAuthenticator
from presentation.http.knowledge_schemas import (
    BatchCreate,
    BatchNoteBody,
    NoteCreate,
    NotePatch,
    ReferenceBody,
    SourceCreate,
    SourcePatch,
)
from presentation.http.paths import (
    IMPORTS_PATH,
    NOTES_PATH,
    SEARCH_PATH,
    SOURCES_PATH,
    TAGS_PATH,
)
from presentation.http.require_user import user_api
from presentation.http.validation import ErrorResponse

logger = structlog.get_logger(__name__)


# 業務上の失敗を、HTTP のステータスに対応させる。
_STATUS_BY_ERROR: tuple[tuple[type[Exception], int], ...] = (
    (InvalidInputError, 422),
    (KnowledgeNotFoundError, 404),
    (ConflictError, 409),
)


def register_knowledge_errors(app: FastAPI) -> None:
    @app.exception_handler(GraphUnavailableError)
    async def unavailable(request: Request, error: GraphUnavailableError) -> JSONResponse:
        # 原因の詳細には接続先が含まれ得るため、型名だけを残す。
        logger.warning(
            "knowledge_request_failed",
            error=type(error).__name__,
            cause=type(error.__cause__).__name__,
        )
        return JSONResponse(
            {"message": "ナレッジグラフに接続できません。時間をおいて再試行してください。"},
            status_code=503,
        )

    def error_handler(status: int):
        async def handler(request: Request, error: Exception) -> JSONResponse:
            message = str(error)
            if isinstance(error, InvalidInputError):
                # 参照先の存在確認やリンクの検証で入力 ID を含む場合がある。
                if message.startswith(("Unknown source:", "Unknown note:")):
                    message = message.partition(":")[0]
                elif "id" in request.path_params:
                    message = message.removeprefix(f"{request.path_params['id']}: ")
            return JSONResponse({"message": message}, status_code=status)

        return handler

    for error_type, status in _STATUS_BY_ERROR:
        app.add_exception_handler(error_type, error_handler(status))


# 旧 API と同じ int 変換で小数表記を拒否する。文字列の長さは空白除去後に判定する。
_Limit = Annotated[int, Query(ge=1, le=MAX_LIST_LIMIT), BeforeValidator(int)]
_Offset = Annotated[int, Query(ge=0, le=MAX_LIST_OFFSET), BeforeValidator(int)]
_Kind = Annotated[str | None, Query(max_length=MAX_KIND_LENGTH), BeforeValidator(str.strip)]
_Tag = Annotated[str | None, Query(max_length=MAX_TAG_LENGTH), BeforeValidator(str.strip)]
_Search = Annotated[str, Query(max_length=MAX_SEARCH_NAME_LENGTH), BeforeValidator(str.strip)]
_Force = Annotated[str | None, Query(description="true のみ強制削除を有効にする")]


def _to_references(items: Sequence[ReferenceBody] | None) -> list[Reference] | None:
    """入力の参照をドメインの値に変換する。未指定 (None) はそのまま返す。"""
    if items is None:
        return None
    return [Reference(item.source_id, item.location) for item in items]


def _to_batch_note(note: BatchNoteBody) -> BatchNote:
    return BatchNote(
        title=note.title,
        kind=note.kind,
        body=note.body,
        key=note.key,
        references=[BatchReference(**r.model_dump()) for r in note.references or []],
        tags=note.tags or [],
        related_notes=note.related_notes or [],
        related_note_keys=note.related_note_keys or [],
    )


def _search_results(subgraph: Subgraph) -> dto.SearchResponse:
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
    return dto.SearchResponse(results=results, truncated=subgraph.truncated)


def register_knowledge_routes(
    router: APIRouter, authenticator: IdTokenAuthenticator, container: Container
) -> None:
    api = user_api(authenticator)
    api.responses.update({code: {"model": ErrorResponse} for code in (404, 409)})

    @api.get(NOTES_PATH)
    async def list_notes(
        tag: _Tag = None,
        kind: _Kind = None,
        limit: _Limit = DEFAULT_LIST_LIMIT,
        offset: _Offset = 0,
    ) -> dto.NoteListResponse:
        notes = await asyncio.to_thread(
            container.list_notes.execute,
            tag,
            kind,
            limit,
            offset,
        )
        return dto.NoteListResponse.model_validate({"notes": notes})

    @api.get(SOURCES_PATH)
    async def list_sources(
        kind: _Kind = None, limit: _Limit = DEFAULT_LIST_LIMIT, offset: _Offset = 0
    ) -> dto.SourceListResponse:
        sources = await asyncio.to_thread(
            container.list_sources.execute,
            kind,
            limit,
            offset,
        )
        return dto.SourceListResponse.model_validate({"sources": sources})

    @api.get(TAGS_PATH)
    async def list_tags() -> dto.TagListResponse:
        tags = await asyncio.to_thread(container.list_tags.execute)
        return dto.TagListResponse.model_validate({"tags": tags})

    @api.get(f"{NOTES_PATH}/{{id:path}}")
    async def get_note(id: str) -> dto.NoteResponse:
        note = await asyncio.to_thread(container.get_note.execute, id)
        return dto.NoteResponse.model_validate(note)

    @api.get(f"{SOURCES_PATH}/{{id:path}}")
    async def get_source(id: str) -> dto.SourceResponse:
        source = await asyncio.to_thread(container.get_source.execute, id)
        return dto.SourceResponse.model_validate(source)

    @api.post(NOTES_PATH, status_code=201)
    async def create_note(new: NoteCreate) -> dto.CreatedResponse:
        id = await asyncio.to_thread(
            container.create_note.execute,
            new.title,
            new.kind,
            new.body,
            references=_to_references(new.references) or [],
            tags=new.tags or [],
            related_notes=new.related_notes or [],
        )
        return dto.CreatedResponse(id=id)

    @api.post(SOURCES_PATH, status_code=201)
    async def create_source(new: SourceCreate) -> dto.CreatedResponse:
        id = await asyncio.to_thread(
            container.create_source.execute, new.title, new.kind, new.url, new.summary
        )
        return dto.CreatedResponse(id=id)

    @api.post(IMPORTS_PATH, status_code=201)
    async def import_knowledge(batch: BatchCreate) -> dto.BatchCreatedResponse:
        created = await asyncio.to_thread(
            container.create_knowledge_batch.execute,
            [BatchSource(**source.model_dump()) for source in batch.sources or []],
            [_to_batch_note(note) for note in batch.notes or []],
        )
        return dto.BatchCreatedResponse.model_validate(created)

    @api.patch(f"{NOTES_PATH}/{{id:path}}")
    async def update_note(id: str, patch: NotePatch) -> dto.NoteResponse:
        update = NoteUpdate(
            title=patch.title,
            kind=patch.kind,
            body=patch.body,
            references=_to_references(patch.references),
            tags=patch.tags,
            related_notes=patch.related_notes,
            add_references=_to_references(patch.add_references),
            remove_references=patch.remove_references,
            add_tags=patch.add_tags,
            remove_tags=patch.remove_tags,
            add_related_notes=patch.add_related_notes,
            remove_related_notes=patch.remove_related_notes,
        )
        note = await asyncio.to_thread(container.update_note.execute, id, update)
        return dto.NoteResponse.model_validate(note)

    @api.patch(f"{SOURCES_PATH}/{{id:path}}")
    async def update_source(id: str, patch: SourcePatch) -> dto.SourceResponse:
        source = await asyncio.to_thread(
            container.update_source.execute, id, patch.title, patch.kind, patch.url, patch.summary
        )
        return dto.SourceResponse.model_validate(source)

    @api.delete(f"{NOTES_PATH}/{{id:path}}")
    async def delete_note(id: str) -> dto.DeletedResponse:
        await asyncio.to_thread(container.delete_note.execute, id)
        return dto.DeletedResponse(id=id)

    @api.delete(f"{SOURCES_PATH}/{{id:path}}")
    async def delete_source(id: str, force: _Force = None) -> dto.DeletedResponse:
        await asyncio.to_thread(container.delete_source.execute, id, force == "true")
        return dto.DeletedResponse(id=id)

    @api.delete(f"{TAGS_PATH}/{{name:path}}")
    async def delete_tag(name: str, force: _Force = None) -> dto.DeletedTagResponse:
        await asyncio.to_thread(container.delete_tag.execute, name, force == "true")
        return dto.DeletedTagResponse(name=name.strip())

    @api.get(SEARCH_PATH)
    async def search(q: _Search = "") -> dto.SearchResponse:
        subgraph = await asyncio.to_thread(container.search_related_nodes.execute, q)
        return _search_results(subgraph)

    router.include_router(api)
