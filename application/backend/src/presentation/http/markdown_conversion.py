from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse

from domain.markdown_conversion.ports.chapter_classifier import ClassificationFailed
from domain.markdown_conversion.use_cases.convert_book_to_markdown import ConvertBookToMarkdown
from domain.markdown_conversion.utils.markdown import ChapterHeading, ContentChanged
from presentation.http.auth import IdTokenAuthenticator
from presentation.http.paths import MARKDOWN_CONVERSIONS_PATH
from presentation.http.require_user import require_user

MAX_BYTES = 5 * 1024 * 1024


class ConversionResponse(BaseModel):
    status: Literal["success", "review_required"]
    file_name: str
    markdown: str | None
    chapters: list[ChapterHeading]
    warnings: list[str]
    archived: bool
    candidate_count: int
    llm_calls: int


def _error(status: int, message: str):
    return JSONResponse({"message": message}, status_code=status)


def register_markdown_route(
    router: APIRouter, authenticator: IdTokenAuthenticator, convert: ConvertBookToMarkdown
) -> None:
    @router.post(
        MARKDOWN_CONVERSIONS_PATH,
        dependencies=[Depends(require_user(authenticator))],
        response_model=ConversionResponse,
        openapi_extra={
            "requestBody": {
                "required": True,
                "content": {
                    "multipart/form-data": {
                        "schema": {
                            "type": "object",
                            "required": ["file"],
                            "properties": {"file": {"type": "string", "format": "binary"}},
                        }
                    }
                },
            }
        },
    )
    async def convert_markdown(request: Request):
        try:
            async with request.form(max_files=1, max_fields=0) as form:
                file = form.get("file")
                if not isinstance(file, UploadFile) or not file.filename:
                    return _error(422, "ファイルを1つ選択してください。")
                name = file.filename.replace("\\", "/").split("/")[-1]
                if not name.lower().endswith(".txt"):
                    return _error(400, ".txt ファイルを指定してください。")
                raw = await file.read(MAX_BYTES + 1)
        except HTTPException:
            return _error(422, "アップロード形式が正しくありません。")
        if len(raw) > MAX_BYTES:
            return _error(413, "ファイルは5 MiB以下にしてください。")
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            return _error(400, "UTF-8のテキストを指定してください。")
        if "\x00" in text or not text.strip():
            return _error(422, "有効なテキストがありません。")
        try:
            result = await convert.execute(text)
        except ClassificationFailed:
            return _error(502, "Geminiの判定を取得できませんでした。")
        except TimeoutError:
            return _error(504, "Geminiの判定がタイムアウトしました。")
        except ContentChanged:
            return _error(500, "原文保持の検証に失敗したため出力を中止しました。")
        return ConversionResponse(
            status="review_required" if result.warnings else "success",
            file_name=name[:-4] + ".md",
            markdown=result.markdown,
            chapters=result.chapters,
            warnings=result.warnings,
            archived=result.archived,
            candidate_count=result.candidate_count,
            llm_calls=result.llm_calls,
        )
