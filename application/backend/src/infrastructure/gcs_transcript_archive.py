import asyncio
import hashlib
import time
from datetime import UTC, datetime

import structlog
from google.cloud import storage
from google.cloud.storage.retry import DEFAULT_RETRY

from domain.transcription.entities.transcript_format import TranscriptFormat
from domain.transcription.errors import ArchiveFailed

logger = structlog.get_logger(__name__)

_PREFIX = "transcripts/"
# 応答を待たせる上限
_DEADLINE_SECONDS = 10
# 1 回の通信と、再試行を打ち切るまでの時間
_ATTEMPT_SECONDS = 5
_FILE_TYPES = {
    TranscriptFormat.TEXT: ("txt", "text/plain; charset=utf-8"),
    TranscriptFormat.MARKDOWN: ("md", "text/markdown; charset=utf-8"),
}


class GcsTranscriptArchive:
    """整形した本文を、UTF-8 のファイルとして Cloud Storage に保存する。

    オブジェクトがない場合だけ作成するため、バケットへの作成権限だけで動く。
    バケット名と本文はログに出さない。
    """

    def __init__(self, project_id: str, bucket_name: str) -> None:
        self._project_id = project_id
        self._bucket_name = bucket_name
        self._client: storage.Client | None = None

    async def save(self, text: str, output_format: TranscriptFormat) -> None:
        started = time.monotonic()
        try:
            async with asyncio.timeout(_DEADLINE_SECONDS):
                await asyncio.to_thread(self._upload, text, output_format)
        except Exception as e:
            logger.warning(
                "transcript_archive_failed",
                text_chars=len(text),
                duration_ms=round((time.monotonic() - started) * 1000),
                error_type=type(e).__name__,
            )
            raise ArchiveFailed(type(e).__name__) from e

    def _upload(self, text: str, output_format: TranscriptFormat) -> None:
        # クライアントの作成は認証情報の取得を伴うため、初回の保存で作る。
        if self._client is None:
            self._client = storage.Client(project=self._project_id)
        data = text.encode("utf-8")
        extension, content_type = _FILE_TYPES[output_format]
        saved_at = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        name = f"{_PREFIX}{saved_at}-{hashlib.sha256(data).hexdigest()}.{extension}"
        self._client.bucket(self._bucket_name).blob(name).upload_from_string(
            data,
            content_type=content_type,
            if_generation_match=0,
            timeout=_ATTEMPT_SECONDS,
            retry=DEFAULT_RETRY.with_timeout(_ATTEMPT_SECONDS),
        )
