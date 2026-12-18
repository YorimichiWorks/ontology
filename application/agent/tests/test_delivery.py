import asyncio
import base64
import hmac
import json
from time import time
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from google.api_core.exceptions import (
    AlreadyExists,
    NotFound,
    PreconditionFailed,
    ServiceUnavailable,
)
from linebot.v3.messaging.exceptions import ApiException

from core.delivery import build_delivery
from domain.chat.ports.delivery import Job
from domain.chat.use_cases.deliver import Deliver
from domain.chat.use_cases.reply import Reply
from infrastructure.line_messenger import LineMessenger
from infrastructure.line_tasks import LineTasks, signature
from presentation.webhook import webhook
from presentation.worker import worker


def test_queue_and_retry():
    assistant, messenger = AsyncMock(), AsyncMock()
    assistant.answer.return_value = "回答"
    messenger.reply.side_effect = [TimeoutError(), None]
    reply = Reply(assistant, messenger)
    with patch("infrastructure.line_tasks.tasks_v2.CloudTasksAsyncClient") as client:
        queue = LineTasks("projects/p/locations/r/queues/q", "https://worker", "secret")
    create = client.return_value.create_task = AsyncMock(
        side_effect=[ServiceUnavailable("down"), None, AlreadyExists("duplicate")]
    )
    bucket = MagicMock()
    blob = bucket.blob.return_value
    blob.generation = 0
    states = []

    def reload():
        if not states:
            raise NotFound("new")

    def save(value, *, if_generation_match, content_type):
        assert if_generation_match == blob.generation
        blob.generation += 1
        states.append(json.loads(value))
        blob.download_as_bytes.return_value = value.encode()

    blob.reload.side_effect = reload
    blob.upload_from_string.side_effect = save
    app = FastAPI()
    app.include_router(webhook("secret", {"u"}, reply, queue=queue))
    with patch("core.delivery.storage.Client") as client_factory:
        client_factory.return_value.bucket.return_value = bucket
        delivery = build_delivery("test-bucket", reply)
    app.include_router(worker("secret", delivery))
    event = {
        "type": "message",
        "source": {"type": "user", "userId": "u"},
        "message": {"type": "text", "text": "質問"},
        "webhookEventId": "id",
        "replyToken": "token",
    }
    body = json.dumps({"events": [event, event]}).encode()
    headers = {
        "x-line-signature": base64.b64encode(
            hmac.digest(b"secret", body, "sha256")
        ).decode()
    }
    with TestClient(app) as http:
        for code in (503, 200, 200):
            assert (
                http.post(
                    "/api/v1/line/webhook", content=body, headers=headers
                ).status_code
                == code
            )
        assert create.await_count == 3
        tasks = [call.kwargs["task"] for call in create.await_args_list]
        assert len({task.name for task in tasks}) == 1
        assistant.answer.assert_not_awaited()
        req = tasks[1].http_request
        assert req.url == "https://worker/internal/line-reply"

        def post(data):
            return http.post(
                "/internal/line-reply", content=data, headers=dict(req.headers)
            ).status_code

        assert post(req.body + b" ") == 401
        blob.upload_from_string.side_effect = PreconditionFailed("race")
        assert post(req.body) == 503
        assistant.answer.assert_not_awaited()
        blob.upload_from_string.side_effect = save
        assert post(req.body) == 503
        assert states[-1] == {"status": "retry", "answer": "回答"}
        assert post(req.body) == post(req.body) == 200
        assert states[-1] == {"status": "success"}
        assistant.answer.assert_awaited_once_with("u", "質問")
        assert messenger.reply.await_count == 2
        messenger.reply.assert_awaited_with("token", "回答")


def test_lease_and_deadline():
    record, reply = AsyncMock(), AsyncMock()
    delivery = Deliver(lambda key: record, reply)
    reply.send.return_value = "success"
    job = Job("id", "u", "q", "t", time() + 55)
    record.read.return_value = {"status": "generating", "lease": time() + 40}
    assert not asyncio.run(delivery.execute(job))
    record.write.assert_not_awaited()
    record.read.return_value = {"status": "ready", "answer": "saved"}
    assert asyncio.run(delivery.execute(Job("id", "u", "q", "t", 0)))
    record.write.assert_awaited_once_with({"status": "failed"})
    reply.send.assert_not_awaited()
    record.read.return_value = {"status": "sending", "lease": 0, "answer": "saved"}
    assert asyncio.run(delivery.execute(job))
    reply.generate.assert_not_awaited()
    reply.send.assert_awaited_once_with("t", "saved")


def test_used_token_stops_retry():
    record = AsyncMock()
    record.read.return_value = {"status": "ready", "answer": "saved"}
    job = Job("id", "u", "q", "t", time() + 55)
    messenger = LineMessenger("access")
    with patch.object(messenger, "_send", side_effect=ApiException(status=400)):
        delivery = Deliver(lambda key: record, Reply(AsyncMock(), messenger))
        assert asyncio.run(delivery.execute(job))
    record.write.assert_awaited_with({"status": "failed"})


def test_worker_uses_injected_delivery():

    delivery = AsyncMock(spec=Deliver)
    delivery.execute.side_effect = [False, True]
    app = FastAPI()
    app.include_router(worker("secret", delivery))
    job = Job("id", "u", "q", "t", 123)
    body = json.dumps(vars(job)).encode()
    headers = {"x-task-signature": signature("secret", body)}
    with TestClient(app) as client:
        for status in (503, 200):
            response = client.post(
                "/internal/line-reply", content=body, headers=headers
            )
            assert response.status_code == status
            delivery.execute.assert_awaited_with(job)


def test_record_created_per_execution():
    first, second = AsyncMock(), AsyncMock()
    first.read.return_value = {"status": "generating", "lease": time() + 40}
    second.read.return_value = {"status": "success"}
    factory = MagicMock(side_effect=[first, second])
    delivery = Deliver(factory, AsyncMock())
    job = Job("id", "u", "q", "t", time() + 55)
    assert not asyncio.run(delivery.execute(job))
    assert asyncio.run(delivery.execute(job))
    assert [call.args for call in factory.call_args_list] == [("id",), ("id",)]
