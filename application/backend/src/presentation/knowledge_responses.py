"""HTTP と MCP で公開するナレッジの項目。"""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class _Attributes(BaseModel):
    model_config = ConfigDict(from_attributes=True, strict=True)


class LinkedResponse(_Attributes):
    id: str
    title: str


class SummaryResponse(LinkedResponse):
    kind: str
    updated_at: str | None


class ReferenceResponse(_Attributes):
    source_id: str
    title: str
    location: str | None


class NoteResponse(SummaryResponse):
    body: str
    references: tuple[ReferenceResponse, ...]
    tags: tuple[str, ...]
    related_notes: tuple[LinkedResponse, ...]


class SourceResponse(SummaryResponse):
    url: str | None
    summary: str | None
    referenced_by: tuple[LinkedResponse, ...]


class TagResponse(_Attributes):
    name: str
    note_count: int


class NoteListResponse(BaseModel):
    notes: list[SummaryResponse]


class SourceListResponse(BaseModel):
    sources: list[SummaryResponse]


class TagListResponse(BaseModel):
    tags: list[TagResponse]


class CreatedResponse(BaseModel):
    id: str


class BatchItemResponse(LinkedResponse):
    key: str | None


class BatchCreatedResponse(_Attributes):
    sources: tuple[BatchItemResponse, ...]
    notes: tuple[BatchItemResponse, ...]


class DeletedResponse(BaseModel):
    id: str
    status: Literal["deleted"] = "deleted"


class DeletedTagResponse(BaseModel):
    name: str
    status: Literal["deleted"] = "deleted"


class SearchResultResponse(BaseModel):
    type: Literal["note", "source", "tag"]
    id: str
    title: str
    kind: str | None


class SearchResponse(BaseModel):
    results: list[SearchResultResponse]
    truncated: bool
