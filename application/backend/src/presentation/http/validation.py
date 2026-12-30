from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from starlette.requests import Request
from starlette.responses import JSONResponse

from presentation.http.knowledge_schemas import (
    BatchCreate,
    BatchNoteBody,
    BatchReferenceBody,
    BatchSourceBody,
    NoteCreate,
    NotePatch,
    ReferenceBody,
    SourceCreate,
    SourcePatch,
)


class ErrorResponse(BaseModel):
    message: str


# extra_forbidden の loc には任意のキーが入る。公開済みの項目名と配列添字だけを返す。
_PUBLIC_FIELDS = {
    "id",
    "limit",
    "offset",
    "tag",
    "kind",
    "q",
    "pages",
    "format",
    "text",
    "failed",
} | {
    name
    for model in (
        BatchCreate,
        BatchNoteBody,
        BatchSourceBody,
        BatchReferenceBody,
        NoteCreate,
        NotePatch,
        SourceCreate,
        SourcePatch,
        ReferenceBody,
    )
    for name in model.model_fields
}


async def validation_error(request: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, RequestValidationError)
    fields = set()
    for issue in error.errors():
        path = issue["loc"][1:]
        if (
            issue["type"] != "json_invalid"
            and path
            and all(isinstance(key, int) or key in _PUBLIC_FIELDS for key in path)
        ):
            fields.add(".".join(map(str, path)))
    message = "リクエストの内容が正しくありません"
    message += ": " + ", ".join(sorted(fields)) if fields else "。"
    return JSONResponse({"message": message}, status_code=422)
