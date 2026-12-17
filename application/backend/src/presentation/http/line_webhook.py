import base64
import hashlib
import hmac
import json
from collections.abc import Awaitable, Callable

import structlog
from fastmcp import FastMCP
from pydantic import BaseModel, Field, ValidationError
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from domain.line_bot.errors import ReplyFailed
from domain.line_bot.use_cases.reply_to_mention import ReplyToMention
from presentation.http.paths import LINE_WEBHOOK_PATH

logger = structlog.get_logger(__name__)

_Handler = Callable[[Request], Awaitable[Response]]


class _Mentionee(BaseModel):
    index: int = 0
    length: int = 0
    is_self: bool = Field(default=False, alias="isSelf")


class _Mention(BaseModel):
    mentionees: list[_Mentionee] = []


class _Message(BaseModel):
    type: str = ""
    text: str = ""
    mention: _Mention | None = None


class _Event(BaseModel):
    type: str = ""
    reply_token: str | None = Field(default=None, alias="replyToken")
    message: _Message | None = None


class _Payload(BaseModel):
    events: list[_Event] = []


def _is_valid_signature(channel_secret: bytes, body: bytes, signature: str | None) -> bool:
    """X-Line-Signature(ボディの HMAC-SHA256 を Base64 にした値)を検証する。"""
    if not signature:
        return False
    digest = hmac.new(channel_secret, body, hashlib.sha256).digest()
    expected = base64.b64encode(digest).decode()
    return hmac.compare_digest(expected, signature)


def _is_mention_of_bot(event: _Event) -> bool:
    message = event.message
    if event.type != "message" or message is None or message.type != "text":
        return False
    if message.mention is None:
        return False
    return any(mentionee.is_self for mentionee in message.mention.mentionees)


def _extract_keyword(message: _Message) -> str:
    """本文からメンション部分を除いた、検索語にする文字列を返す。

    mentionees の index と length は UTF-16 のコードユニット単位である。
    """
    units = message.text.encode("utf-16-le")
    ranges = sorted(
        (mentionee.index, mentionee.index + mentionee.length)
        for mentionee in (message.mention.mentionees if message.mention else [])
    )
    kept = bytearray()
    position = 0
    for start, end in ranges:
        start = max(start, position)
        kept += units[position * 2 : start * 2]
        position = max(end, position)
    kept += units[position * 2 :]
    return kept.decode("utf-16-le", errors="ignore")


def create_line_webhook_handler(
    channel_secret: bytes, reply_to_mention: ReplyToMention
) -> _Handler:
    async def handler(request: Request) -> Response:
        # 署名はパースする前の生のボディに対して検証する。
        body = await request.body()
        if not _is_valid_signature(channel_secret, body, request.headers.get("x-line-signature")):
            return JSONResponse({"message": "署名が正しくありません。"}, status_code=401)

        try:
            payload = _Payload.model_validate(json.loads(body))
        except (ValueError, ValidationError):
            # メッセージの本文を含み得るため、エラーの内容は返さない。
            return JSONResponse(
                {"message": "リクエストの形式が正しくありません。"}, status_code=400
            )

        for event in payload.events:
            if not _is_mention_of_bot(event) or not event.reply_token:
                continue
            try:
                await reply_to_mention.execute(event.reply_token, _extract_keyword(event.message))
            except ReplyFailed:
                # 返信トークンは再利用できないため、LINE に再送を求めず次のイベントへ進む。
                logger.warning("line_mention_reply_skipped")
        return JSONResponse({})

    return handler


def register_line_webhook_route(
    mcp: FastMCP, channel_secret: bytes, reply_to_mention: ReplyToMention
) -> None:
    mcp.custom_route(LINE_WEBHOOK_PATH, methods=["POST"])(
        create_line_webhook_handler(channel_secret, reply_to_mention)
    )
