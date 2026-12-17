import pytest
from pydantic import ValidationError

from core.config import Settings


def test_reads_graph_search_hops_from_environment(monkeypatch):
    monkeypatch.setenv("GRAPH_SEARCH_HOPS", "3")

    assert Settings(_env_file=None).graph_search_hops == 3


@pytest.mark.parametrize("hops", [0, 4])
def test_rejects_graph_search_hops_out_of_range(hops):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, graph_search_hops=hops)


def test_document_ai_defaults():
    settings = Settings(_env_file=None)

    assert settings.document_ai_location == "us"
    assert settings.document_ai_timeout_seconds == 30
    assert settings.document_ai_max_concurrency == 8
    assert settings.document_ai_project_id is None
    assert settings.document_ai_processor_id is None


def test_transcription_settings_are_required_to_build():
    from core.auth import build_id_token_authenticator
    from core.container import build_transcribe_image

    settings = Settings(_env_file=None)
    with pytest.raises(ValueError, match="DOCUMENT_AI_PROJECT_ID, DOCUMENT_AI_PROCESSOR_ID"):
        build_transcribe_image(settings)
    with pytest.raises(ValueError, match="ID_TOKEN_AUDIENCE, FRONTEND_ORIGIN, AUTH_ALLOWED_EMAILS"):
        build_id_token_authenticator(settings)


@pytest.mark.parametrize(("bucket", "archives"), [(None, False), ("", False), ("b", True)])
def test_archive_is_built_only_with_bucket(bucket, archives):
    from core.container import build_format_transcript, build_transcribe_image

    settings = Settings(
        _env_file=None,
        document_ai_project_id="proj",
        document_ai_processor_id="proc",
        document_ai_archive_bucket=bucket,
    )

    assert (build_transcribe_image(settings)._archive is not None) is archives
    assert (build_format_transcript(settings)._archive is not None) is archives


def test_line_is_disabled_when_not_configured():
    from core.container import build_reply_to_mention

    assert build_reply_to_mention(Settings(_env_file=None)) is None


def test_line_requires_both_secret_and_token():
    from core.container import build_reply_to_mention

    with pytest.raises(ValueError, match="LINE_CHANNEL_ACCESS_TOKEN"):
        build_reply_to_mention(Settings(_env_file=None, line_channel_secret="s"))


def test_line_is_enabled_when_fully_configured():
    from core.container import build_reply_to_mention

    settings = Settings(
        _env_file=None,
        line_channel_secret="s",
        line_channel_access_token="t",
        neo4j_uri="neo4j://localhost:7687",
        neo4j_password="p",
    )
    assert build_reply_to_mention(settings) is not None
