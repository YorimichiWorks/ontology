import asyncio
import time

import structlog
from google.api_core import exceptions as gcp_exceptions
from google.cloud import storage
from google.cloud.storage.retry import DEFAULT_RETRY

from domain.transcription.errors import ArchiveFailed

logger = structlog.get_logger(__name__)

_PREFIX = "document-ai/"
# 応答を待たせる上限。Document AI のタイムアウトと合わせて Cloud Run の制限に収める。
_DEADLINE_SECONDS = 10
# 1 回の通信と、再試行を打ち切るまでの時間
_ATTEMPT_SECONDS = 5


class GcsRecognitionArchive:
    """認識結果の JSON を Cloud Storage に保存する。

    オブジェクトがない場合だけ作成するため、バケットへの作成権限だけで動く。
    バケット名と JSON の内容はログに出さない。
    """

    def __init__(self, project_id: str, bucket_name: str) -> None:
        self._project_id = project_id
        self._bucket_name = bucket_name
        self._client: storage.Client | None = None

    async def save(self, image_sha256: str, raw_json: bytes) -> None:
        started = time.monotonic()
        try:
            async with asyncio.timeout(_DEADLINE_SECONDS):
                await asyncio.to_thread(self._upload, f"{_PREFIX}{image_sha256}.json", raw_json)
        except Exception as e:
            logger.warning(
                "recognition_archive_failed",
                json_bytes=len(raw_json),
                duration_ms=round((time.monotonic() - started) * 1000),
                error_type=type(e).__name__,
            )
            raise ArchiveFailed(type(e).__name__) from e

    def _upload(self, name: str, raw_json: bytes) -> None:
        # クライアントの作成は認証情報の取得を伴うため、初回の保存で作る。
        if self._client is None:
            self._client = storage.Client(project=self._project_id)
        blob = self._client.bucket(self._bucket_name).blob(name)
        try:
            blob.upload_from_string(
                raw_json,
                content_type="application/json",
                if_generation_match=0,
                timeout=_ATTEMPT_SECONDS,
                retry=DEFAULT_RETRY.with_timeout(_ATTEMPT_SECONDS),
            )
        except gcp_exceptions.PreconditionFailed:
            return  # 同じ画像の結果が保存済み
