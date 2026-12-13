import asyncio
import time

import structlog
from google.api_core import exceptions as gcp_exceptions
from google.cloud import documentai_v1 as documentai
from google.protobuf.json_format import MessageToJson

from domain.transcription.entities.recognition_result import RecognitionResult
from domain.transcription.errors import RecognitionFailed, RecognitionRateLimited

logger = structlog.get_logger(__name__)

_LANGUAGE_HINTS = ["ja"]


class DocumentAiRecognizer:
    """Document AI の OCR プロセッサで画像の文字を読み取る。

    自動の再試行はしない。再試行は呼び出し側(frontend)に任せる。
    画像と本文はログに出さない。
    """

    def __init__(
        self,
        project_id: str,
        location: str,
        processor_id: str,
        timeout_seconds: float,
        max_concurrency: int,
    ) -> None:
        self._location = location
        self._processor_name = (
            f"projects/{project_id}/locations/{location}/processors/{processor_id}"
        )
        self._timeout = timeout_seconds
        self._max_concurrency = max_concurrency
        self._active = 0
        self._client: documentai.DocumentProcessorServiceAsyncClient | None = None

    async def recognize(self, image: bytes, mime_type: str) -> RecognitionResult:
        # 同時実行が上限なら、待たせずに断る。待機を積むと、Cloud Run の
        # タイムアウトまでリクエストが溜まる。単一のイベントループ上の計数で足りる。
        if self._active >= self._max_concurrency:
            logger.warning("recognition_rejected", reason="concurrency_limit")
            raise RecognitionRateLimited("backend concurrency limit reached")

        self._active += 1
        started = time.monotonic()
        try:
            response = await self._client_for_location().process_document(
                request=self._request(image, mime_type),
                retry=None,
                timeout=self._timeout,
            )
        except gcp_exceptions.ResourceExhausted as e:
            self._log_failure(mime_type, image, started, e)
            raise RecognitionRateLimited("document ai quota exceeded") from e
        except Exception as e:
            self._log_failure(mime_type, image, started, e)
            raise RecognitionFailed(type(e).__name__) from e
        finally:
            self._active -= 1

        text = response.document.text
        logger.info(
            "recognition_succeeded",
            mime_type=mime_type,
            image_bytes=len(image),
            text_length=len(text),
            duration_ms=round((time.monotonic() - started) * 1000),
        )
        # 大きな応答の変換でイベントループを止めないよう、別スレッドで行う。
        raw_json = await asyncio.to_thread(self._to_json, response.document)
        return RecognitionResult(text=text, raw_json=raw_json)

    def _request(self, image: bytes, mime_type: str) -> documentai.ProcessRequest:
        return documentai.ProcessRequest(
            name=self._processor_name,
            raw_document=documentai.RawDocument(content=image, mime_type=mime_type),
            process_options=documentai.ProcessOptions(
                ocr_config=documentai.OcrConfig(
                    hints=documentai.OcrConfig.Hints(language_hints=_LANGUAGE_HINTS)
                )
            ),
        )

    @staticmethod
    def _to_json(document: documentai.Document) -> bytes | None:
        """ページ画像と入力の画像を除いた JSON にする。document は書き換わる。"""
        try:
            del document.content
            for page in document.pages:
                del page.image
            # Document.to_json は日本語を \\uXXXX にするため、protobuf の関数を使う。
            return MessageToJson(
                documentai.Document.pb(document), indent=None, ensure_ascii=False
            ).encode()
        except Exception as e:
            logger.warning("recognition_json_failed", error_type=type(e).__name__)
            return None

    def _client_for_location(self) -> documentai.DocumentProcessorServiceAsyncClient:
        # 非同期クライアントはイベントループの上で作る必要があるため、初回の呼び出しで作る。
        if self._client is None:
            self._client = documentai.DocumentProcessorServiceAsyncClient(
                client_options={"api_endpoint": f"{self._location}-documentai.googleapis.com"}
            )
        return self._client

    @staticmethod
    def _log_failure(mime_type: str, image: bytes, started: float, error: Exception) -> None:
        logger.warning(
            "recognition_failed",
            mime_type=mime_type,
            image_bytes=len(image),
            duration_ms=round((time.monotonic() - started) * 1000),
            error_type=type(error).__name__,
        )
