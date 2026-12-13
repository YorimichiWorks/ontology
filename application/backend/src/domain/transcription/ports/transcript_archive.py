from typing import Protocol

from domain.transcription.entities.transcript_format import TranscriptFormat


class TranscriptArchive(Protocol):
    async def save(self, text: str, output_format: TranscriptFormat) -> None:
        """整形した本文を保存する。呼び出すたびに 1 件残す。

        保存できない場合は ArchiveFailed を送出する。
        """
        ...
