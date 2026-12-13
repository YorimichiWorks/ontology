import asyncio
import re

import pytest
from google.api_core import exceptions as gcp_exceptions

from domain.transcription.entities.transcript_format import TranscriptFormat
from domain.transcription.errors import ArchiveFailed
from infrastructure.gcs_transcript_archive import GcsTranscriptArchive


class FakeClient:
    """bucket() と blob() を兼ねて、アップロードの呼び出しを記録する。"""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.names = []
        self.uploads = []

    def bucket(self, name):
        self.names.append(name)
        return self

    def blob(self, name):
        self.names.append(name)
        return self

    def upload_from_string(self, data, **kwargs):
        self.uploads.append((data, kwargs))
        if self.error is not None:
            raise self.error


def _save(client: FakeClient, output_format=TranscriptFormat.TEXT) -> None:
    archive = GcsTranscriptArchive("proj", "bucket")
    archive._client = client
    asyncio.run(archive.save("日本語の本文です。", output_format))


@pytest.mark.parametrize(
    ("output_format", "extension", "content_type"),
    [
        (TranscriptFormat.TEXT, "txt", "text/plain; charset=utf-8"),
        (TranscriptFormat.MARKDOWN, "md", "text/markdown; charset=utf-8"),
    ],
)
def test_saves_utf8_file_of_requested_format(output_format, extension, content_type):
    client = FakeClient()

    _save(client, output_format)

    assert client.names[0] == "bucket"
    pattern = rf"transcripts/\d{{8}}T\d{{12}}Z-[0-9a-f]{{64}}\.{extension}"
    assert re.fullmatch(pattern, client.names[1])
    data, kwargs = client.uploads[0]
    assert data == "日本語の本文です。".encode()
    assert kwargs["content_type"] == content_type
    assert kwargs["if_generation_match"] == 0


@pytest.mark.parametrize("error", [gcp_exceptions.Forbidden("denied"), OSError()])
def test_maps_errors_to_archive_failed(error):
    with pytest.raises(ArchiveFailed):
        _save(FakeClient(error))
