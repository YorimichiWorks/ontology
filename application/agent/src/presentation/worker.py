import hmac
import json
import logging

from fastapi import APIRouter, HTTPException, Request
from google.api_core.exceptions import GoogleAPIError
from google.cloud import storage

from domain.chat.ports.delivery import Job
from domain.chat.use_cases.delivery import deliver
from domain.chat.use_cases.reply import Reply
from infrastructure.line_tasks import StorageRecord, signature

logger = logging.getLogger(__name__)


def worker(secret: str, bucket: storage.Bucket, reply: Reply) -> APIRouter:
    router = APIRouter()

    @router.post("/internal/line-reply")
    async def receive(request: Request) -> dict:
        supplied = request.headers.get("x-task-signature", "")
        if len(supplied) != 64 or not supplied.isascii():
            raise HTTPException(401)
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > 1024 * 1024:
                raise HTTPException(413)
            body.extend(chunk)
        if not hmac.compare_digest(signature(secret, body), supplied):
            raise HTTPException(401)
        job = Job(**json.loads(body))
        try:
            done = await deliver(job, StorageRecord(bucket, job.key), reply)
        except (GoogleAPIError, TimeoutError) as exc:
            logger.warning("Delivery interrupted (%s)", type(exc).__name__)
            raise HTTPException(503) from None
        if not done:
            raise HTTPException(503)
        return {}

    return router
