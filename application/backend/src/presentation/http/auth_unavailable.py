import structlog
from starlette.responses import JSONResponse

from presentation.http.auth import IdTokenUnavailable

logger = structlog.get_logger(__name__)


def auth_unavailable_response(error: IdTokenUnavailable) -> JSONResponse:
    """ID トークンを検証できないことを記録し、503 の応答を返す。"""
    logger.warning("id_token_verification_unavailable", cause=type(error.__cause__).__name__)
    return JSONResponse(
        {"message": "認証を確認できませんでした。時間をおいて再試行してください。"},
        status_code=503,
    )
