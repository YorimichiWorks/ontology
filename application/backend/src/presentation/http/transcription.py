from collections.abc import Awaitable, Callable

from fastmcp import FastMCP
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from domain.transcription.errors import (
    EmptyImage,
    ImageTooLarge,
    RecognitionFailed,
    RecognitionRateLimited,
    UnsupportedImageType,
)
from domain.transcription.use_cases.transcribe_image import TranscribeImage
from presentation.http.auth import IdTokenAuthenticator, Unauthorized
from presentation.http.paths import TRANSCRIPTIONS_PATH

# Document AI の分あたりの上限に当たった場合に、待ってもらう秒数
_RETRY_AFTER_SECONDS = 10

_Handler = Callable[[Request], Awaitable[Response]]


def _error(status: int, message: str, headers: dict[str, str] | None = None) -> JSONResponse:
    return JSONResponse({"message": message}, status_code=status, headers=headers)


def create_transcription_handler(
    authenticator: IdTokenAuthenticator, transcribe_image: TranscribeImage
) -> _Handler:
    async def handler(request: Request) -> Response:
        try:
            await authenticator.authenticate(request.headers.get("authorization"))
        except Unauthorized:
            return _error(401, "認証に失敗しました。", {"WWW-Authenticate": "Bearer"})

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
        return JSONResponse({"text": text})

    return handler


def register_transcription_routes(
    mcp: FastMCP, authenticator: IdTokenAuthenticator, transcribe_image: TranscribeImage
) -> None:
    mcp.custom_route(TRANSCRIPTIONS_PATH, methods=["POST"])(
        create_transcription_handler(authenticator, transcribe_image)
    )
