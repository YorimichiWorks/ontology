import asyncio
import json

from google.api_core.exceptions import NotFound
from google.cloud import storage


class StorageRecord:
    def __init__(self, bucket: storage.Bucket, key: str):
        self.blob = bucket.blob(key)
        self.generation = 0

    async def read(self) -> dict:
        try:
            await asyncio.to_thread(self.blob.reload)
        except NotFound:
            return {}
        self.generation = self.blob.generation
        return json.loads(
            await asyncio.to_thread(
                self.blob.download_as_bytes, if_generation_match=self.generation
            )
        )

    async def write(self, state: dict) -> None:
        await asyncio.to_thread(
            self.blob.upload_from_string,
            json.dumps(state, ensure_ascii=False),
            if_generation_match=self.generation,
            content_type="application/json",
        )
        self.generation = self.blob.generation
