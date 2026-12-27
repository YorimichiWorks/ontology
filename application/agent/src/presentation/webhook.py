import asyncio
import base64
import hashlib
import hmac
import json
import logging
from time import time

from cachetools import TTLCache
from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from google.api_core.exceptions import GoogleAPIError

from domain.chat.ports.delivery import Job, Queue
from domain.chat.use_cases.reply import Reply

logger = logging.getLogger(__name__)


def group_question(message: dict) -> str:
    mention = message.get("mention")
    if not isinstance(mention, dict):
        return ""
    entries = mention.get("mentionees")
    if not isinstance(entries, list):
        return ""

    # LINE の位置と長さは UTF-16 コードユニット単位。
    spans = []
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("isSelf") is not True:
            continue
        start, length = entry.get("index"), entry.get("length")
        if (
            type(start) is not int
            or type(length) is not int
            or start < 0
            or length <= 0
        ):
            return ""
        spans.append((2 * start, 2 * (start + length)))
    if not spans:
        return ""
    try:
        raw = message["text"].encode("utf-16-le")
        parts = []
        cursor = 0
        for start, end in sorted(spans):
            if start < cursor or end > len(raw):
                return ""
            parts.append(raw[cursor:start].decode("utf-16-le"))
            cursor = end
        parts.append(raw[cursor:].decode("utf-16-le"))
    except UnicodeError:
        return ""
    return "".join(parts).strip()


def webhook(
    secret: str,
    allowed: set[str],
    reply: Reply,
    groups: set[str] | None = None,
    queue: Queue | None = None,
) -> APIRouter:
    router = APIRouter()
    seen = TTLCache(maxsize=10000, ttl=86400)

    async def process(messages: list[tuple[str, str, str]]) -> None:
        await asyncio.gather(*(reply.execute(*message) for message in messages))

    @router.post("/api/v1/line/webhook")
    async def receive(request: Request, tasks: BackgroundTasks) -> dict:
        deadline = time() + 55
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > 1024 * 1024:
                raise HTTPException(413)
            body.extend(chunk)
        expected = base64.b64encode(hmac.digest(secret.encode(), body, "sha256"))
        if not hmac.compare_digest(
            expected, request.headers.get("x-line-signature", "").encode()
        ):
            raise HTTPException(401)
        try:
            payload = json.loads(body)
        except ValueError as exc:
            raise HTTPException(400) from exc
        if not isinstance(payload, dict) or not isinstance(payload.get("events"), list):
            raise HTTPException(400)
        jobs = {}
        messages = []
        for event in payload["events"]:
            if (
                not isinstance(event, dict)
                or event.get("type") != "message"
                or event.get("mode") == "standby"
            ):
                continue
            source, message = event.get("source"), event.get("message")
            if not isinstance(source, dict) or not isinstance(message, dict):
                continue
            if message.get("type") != "text":
                continue
            user, text = source.get("userId"), message.get("text")
            token, key = (
                event.get("replyToken"),
                event.get("webhookEventId") or message.get("id"),
            )
            if not all(
                isinstance(v, str) and v.strip() for v in (user, text, token, key)
            ):
                continue
            if user not in allowed or key in seen:
                continue
            if source.get("type") == "group":
                group = source.get("groupId")
                text = group_question(message)
                if not text or not isinstance(group, str):
                    continue
                if not groups or group not in groups:
                    # groupId は LINE の画面で確認できないため、登録用に残す。
                    logger.warning("Unallowed LINE group: %r", group)
                    continue
                user = f"group_{group}_{user}"
            elif source.get("type") != "user":
                continue
            if queue is not None:
                digest = hashlib.sha256(key.encode()).hexdigest()
                end = deadline
                timestamp = event.get("timestamp")
                if isinstance(timestamp, int) and event.get("deliveryContext", {}).get(
                    "isRedelivery"
                ):
                    end = min(end, timestamp / 1000 + 1200)
                jobs.setdefault(digest, Job(digest, user, text.strip(), token, end))
                continue
            seen[key] = True
            messages.append((user, text.strip(), token))
        if queue is not None:
            try:
                await asyncio.gather(*(queue.enqueue(job) for job in jobs.values()))
            except (GoogleAPIError, TimeoutError):
                raise HTTPException(503) from None
        if messages:
            tasks.add_task(process, messages)
        return {}

    return router
