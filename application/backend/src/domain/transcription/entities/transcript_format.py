from enum import StrEnum


class TranscriptFormat(StrEnum):
    """整形した本文の出力形式。"""

    TEXT = "text"
    MARKDOWN = "markdown"
