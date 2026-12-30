from collections.abc import Awaitable, Callable

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from domain.transcription.entities.page_text import PageText
from domain.transcription.entities.transcript_format import TranscriptFormat
from domain.transcription.errors import (
    EmptyImage,
    ImageTooLarge,
    InvalidPage,
    RecognitionFailed,
    RecognitionRateLimited,
    TooManyPages,
    UnsupportedImageType,
)
from domain.transcription.use_cases.format_transcript import FormatTranscript
from domain.transcription.use_cases.transcribe_image import TranscribeImage
from presentation.http.auth import IdTokenAuthenticator
from presentation.http.paths import TRANSCRIPT_FORMAT_PATH, TRANSCRIPTIONS_PATH
from presentation.http.require_user import require_user, user_api
from presentation.http.validation import ErrorResponse

# Document AI の分あたりの上限に当たった場合に、待ってもらう秒数
_RETRY_AFTER_SECONDS = 10


def _error(status: int, message: str, headers: dict[str, str] | None = None) -> JSONResponse:
    return JSONResponse({"message": message}, status_code=status, headers=headers)


class TranscriptionResponse(BaseModel):
    text: str


class TranscriptFormatResponse(TranscriptionResponse):
    failed_pages: list[int]


class _PageInput(BaseModel):
    text: str
    failed: bool = False


class _FormatRequest(BaseModel):
    pages: list[_PageInput]
    format: TranscriptFormat = TranscriptFormat.TEXT


_Handler = Callable[[Request], Awaitable[Response | TranscriptionResponse]]


def create_transcription_handler(transcribe_image: TranscribeImage) -> _Handler:
    async def handler(request: Request) -> Response | TranscriptionResponse:
        try:
            async with request.form(max_files=1, max_fields=1) as form:
                image = form.get("image")
                if not isinstance(image, UploadFile):
                    return _error(422, "image に画像を指定してください。")
                content = await image.read()
                mime_type = image.content_type or ""
        except HTTPException:
            return _error(422, "リクエストの形式が正しくありません。")

        try:
            text = await transcribe_image.execute(content, mime_type)
        except UnsupportedImageType:
            return _error(415, "PNG、JPEG、WebP の画像を指定してください。")
        except EmptyImage:
            return _error(422, "画像が空です。")
        except ImageTooLarge:
            return _error(413, "画像が大きすぎます。")
        except RecognitionRateLimited:
            return _error(
                429,
                "混み合っています。時間をおいて再試行してください。",
                {"Retry-After": str(_RETRY_AFTER_SECONDS)},
            )
        except RecognitionFailed:
            return _error(502, "文字起こしに失敗しました。")
        return TranscriptionResponse(text=text)

    return handler


def create_format_handler(
    format_transcript: FormatTranscript,
) -> Callable[[_FormatRequest], Awaitable[Response | TranscriptFormatResponse]]:
    async def handler(body: _FormatRequest) -> Response | TranscriptFormatResponse:
        try:
            pages = [PageText(page.text, page.failed) for page in body.pages]
            transcript = await format_transcript.execute(pages, body.format)
        except TooManyPages:
            return _error(422, "ページ数が上限を超えています。")
        except InvalidPage:
            return _error(422, "失敗したページに本文は指定できません。")
        return TranscriptFormatResponse.model_validate(
            {
                "text": transcript.text,
                "failed_pages": list(transcript.failed_pages),
            }
        )

    return handler


def register_transcription_routes(
    router: APIRouter,
    authenticator: IdTokenAuthenticator,
    transcribe_image: TranscribeImage,
    format_transcript: FormatTranscript,
) -> None:
    router.add_api_route(
        TRANSCRIPTIONS_PATH,
        create_transcription_handler(transcribe_image),
        methods=["POST"],
        name="transcription",
        response_model=TranscriptionResponse,
        openapi_extra={
            "requestBody": {
                "required": True,
                "content": {
                    "multipart/form-data": {
                        "schema": {
                            "type": "object",
                            "required": ["image"],
                            "properties": {"image": {"type": "string", "format": "binary"}},
                        }
                    }
                },
            }
        },
        responses={
            415: {"model": ErrorResponse},
            429: {"model": ErrorResponse},
            502: {"model": ErrorResponse},
            413: {
                "model": ErrorResponse,
                "content": {"text/plain": {"schema": {"type": "string"}}},
            },
        },
        dependencies=[Depends(require_user(authenticator))],
    )
    api = user_api(authenticator)
    api.add_api_route(
        TRANSCRIPT_FORMAT_PATH,
        create_format_handler(format_transcript),
        methods=["POST"],
        name="format",
        response_model=TranscriptFormatResponse,
    )
    router.include_router(api)
