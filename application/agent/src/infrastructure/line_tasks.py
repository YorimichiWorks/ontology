import hmac
import json
from dataclasses import asdict

from google.api_core.exceptions import AlreadyExists
from google.cloud import tasks_v2

from domain.chat.ports.delivery import Job


def signature(secret: str, body: bytes) -> str:
    return hmac.digest(secret.encode(), b"line-task-v1:" + body, "sha256").hex()


class LineTasks:
    def __init__(self, queue: str, url: str, secret: str):
        self.client = tasks_v2.CloudTasksAsyncClient()
        self.queue = queue
        self.url = url
        self.secret = secret

    async def enqueue(self, job: Job) -> None:
        body = json.dumps(asdict(job), ensure_ascii=False).encode()
        task = tasks_v2.Task(
            name=f"{self.queue}/tasks/{job.key}",
            http_request=tasks_v2.HttpRequest(
                url=self.url + "/internal/line-reply",
                http_method=tasks_v2.HttpMethod.POST,
                headers={"X-Task-Signature": signature(self.secret, body)},
                body=body,
            ),
        )
        try:
            await self.client.create_task(
                parent=self.queue, task=task, retry=None, timeout=2
            )
        except AlreadyExists:
            pass
