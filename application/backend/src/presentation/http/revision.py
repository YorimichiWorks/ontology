from fastmcp import FastMCP
from pydantic import BaseModel, Field
from starlette.requests import Request
from starlette.responses import JSONResponse

from domain.revision.ports.reviser import Reviser, RevisionFailed
from presentation.http.auth import IdTokenAuthenticator, Unauthorized


class _Revision(BaseModel):
    text: str = Field(min_length=1, max_length=8000)
    instruction: str = Field(min_length=1, max_length=500)


def register_revision_route(
    server: FastMCP, authenticator: IdTokenAuthenticator, reviser: Reviser | None
) -> None:
    @server.custom_route("/api/v1/revisions", methods=["POST"])
    async def revise(request: Request) -> JSONResponse:
        try:
            await authenticator.authenticate(request.headers.get("authorization"))
        except Unauthorized:
            return JSONResponse({"message": "認証に失敗しました。"}, 401)
        try:
            body = _Revision.model_validate_json(await request.body())
            if not body.text.strip() or not body.instruction.strip():
                raise ValueError
        except ValueError:
            return JSONResponse({"message": "本文と修正指示を確認してください。"}, 422)
        if reviser is None:
            return JSONResponse({"message": "Gemini API キーが未設定です。"}, 503)
        try:
            result = await reviser.revise(body.text, body.instruction)
        except RevisionFailed:
            return JSONResponse({"message": "AI修正に失敗しました。再試行してください。"}, 502)
        return JSONResponse({"text": result}, headers={"Cache-Control": "no-store"})
