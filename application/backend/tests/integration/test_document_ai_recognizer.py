"""実際の Document AI を呼ぶ(手動実行)。

DOCUMENT_AI_TEST_IMAGE(文字が写った PNG のパス)、DOCUMENT_AI_PROJECT_ID、
DOCUMENT_AI_PROCESSOR_ID、および Application Default Credentials が未設定ならスキップする。
"""

import asyncio
import os
from pathlib import Path

import pytest

from infrastructure.document_ai_recognizer import DocumentAiRecognizer

_IMAGE = os.environ.get("DOCUMENT_AI_TEST_IMAGE")
_PROJECT = os.environ.get("DOCUMENT_AI_PROJECT_ID")
_PROCESSOR = os.environ.get("DOCUMENT_AI_PROCESSOR_ID")

pytestmark = pytest.mark.skipif(
    not (_IMAGE and _PROJECT and _PROCESSOR),
    reason="DOCUMENT_AI_TEST_IMAGE and the DOCUMENT_AI_* settings are not set",
)


def test_recognizes_text_from_real_image():
    recognizer = DocumentAiRecognizer(
        _PROJECT, os.environ.get("DOCUMENT_AI_LOCATION", "us"), _PROCESSOR, 30, 1
    )

    result = asyncio.run(recognizer.recognize(Path(_IMAGE).read_bytes(), "image/png"))

    assert result.text.strip()
    assert result.raw_json
