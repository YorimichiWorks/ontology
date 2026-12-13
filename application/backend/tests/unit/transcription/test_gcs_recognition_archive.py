import asyncio

import pytest
from google.api_core import exceptions as gcp_exceptions

from domain.transcription.errors import ArchiveFailed
from infrastructure.gcs_recognition_archive import GcsRecognitionArchive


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


def _save(client: FakeClient) -> None:
    archive = GcsRecognitionArchive("proj", "bucket")
    archive._client = client
    asyncio.run(archive.save("abc", b"{}"))


def test_creates_object_only_if_absent():
    client = FakeClient()

    _save(client)

    assert client.names == ["bucket", "document-ai/abc.json"]
    data, kwargs = client.uploads[0]
    assert data == b"{}"
    assert kwargs["if_generation_match"] == 0
    assert kwargs["content_type"] == "application/json"


def test_existing_object_is_success():
    _save(FakeClient(gcp_exceptions.PreconditionFailed("exists")))


@pytest.mark.parametrize("error", [gcp_exceptions.Forbidden("denied"), OSError()])
def test_maps_errors_to_archive_failed(error):
    with pytest.raises(ArchiveFailed):
        _save(FakeClient(error))
