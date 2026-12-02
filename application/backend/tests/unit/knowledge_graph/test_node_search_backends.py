from unittest.mock import Mock, call

import pytest
from fakes import node
from pydantic import ValidationError

from core.config import Settings
from domain.knowledge_graph.errors import EmbeddingUnavailableError
from infrastructure.bm25_node_search import Bm25NodeSearch
from infrastructure.gemini_node_search import GeminiNodeSearch
from infrastructure.neo4j_graph_repository import Neo4jGraphRepository
from infrastructure.vertex_ai_embedding import VertexAiEmbedding


def _repository(names: dict[str, str]) -> Mock:
    repository = Mock(spec=Neo4jGraphRepository)
    repository.list_search_names.return_value = names
    repository.find_by_keys.side_effect = lambda keys: [node(key, name=names[key]) for key in keys]
    return repository


def test_bm25_ranks_japanese_names_and_respects_limit():
    repository = _repository({"a": "朝", "b": "朝食の記録", "c": "朝食", "d": "読書"})
    search = Bm25NodeSearch(repository)

    assert [result.key for result in search.search("朝食", 1)] == ["c"]
    assert search.search("玄米", 20) == []
    assert [result.key for result in search.search("朝", 20)] == ["a", "c", "b"]


def test_gemini_ranks_names_and_only_embeds_new_titles_on_following_searches():
    names = {"b": "食事", "a": "朝食"}
    repository = _repository(names)
    embedding = Mock(spec=VertexAiEmbedding)
    embedding.embed.side_effect = lambda text, task: {
        "朝ごはん": (1.0, 0.0),
        "朝食": (1.0, 0.0),
        "食事": (0.6, 0.8),
        "夕食": (-1.0, 0.0),
    }[text]
    search = GeminiNodeSearch(repository, embedding)

    assert [result.key for result in search.search("朝ごはん", 20)] == ["a", "b"]
    names["b"] = "夕食"
    assert [result.key for result in search.search("朝ごはん", 20)] == ["a"]
    assert embedding.embed.call_args_list == [
        call("朝ごはん", "RETRIEVAL_QUERY"),
        call("食事", "RETRIEVAL_DOCUMENT"),
        call("朝食", "RETRIEVAL_DOCUMENT"),
        call("朝ごはん", "RETRIEVAL_QUERY"),
        call("夕食", "RETRIEVAL_DOCUMENT"),
    ]


def test_gemini_reuses_all_document_embeddings_above_the_previous_cache_limit():
    names = {str(index): f"ノート {index:04d}" for index in range(8193)}
    embedding = Mock(spec=VertexAiEmbedding)
    embedding.embed.return_value = (1.0, 0.0)
    search = GeminiNodeSearch(_repository(names), embedding)

    assert [result.key for result in search.search("ノート", 1)] == ["0"]
    assert embedding.embed.call_count == len(names) + 1
    embedding.embed.reset_mock()

    assert [result.key for result in search.search("ノート", 1)] == ["0"]
    assert embedding.embed.call_count == 1
    embedding.embed.assert_called_once_with("ノート", "RETRIEVAL_QUERY")


def test_vertex_uses_configured_model_and_normalizes_embedding(monkeypatch):
    auth = Mock(return_value=(Mock(), "example-project"))
    session = Mock()
    monkeypatch.setattr("infrastructure.vertex_ai_embedding.google.auth.default", auth)
    monkeypatch.setattr(
        "infrastructure.vertex_ai_embedding.AuthorizedSession", Mock(return_value=session)
    )
    response = session.post.return_value
    response.json.return_value = {"predictions": [{"embeddings": {"values": [3, 4]}}]}

    embedding = VertexAiEmbedding("example-project", "us-central1", "configured-model")

    assert embedding.embed("朝食", "RETRIEVAL_QUERY") == (0.6, 0.8)
    session.post.assert_called_once_with(
        "https://us-central1-aiplatform.googleapis.com/v1/projects/example-project"
        "/locations/us-central1/publishers/google/models/configured-model:predict",
        json={"instances": [{"content": "朝食", "task_type": "RETRIEVAL_QUERY"}]},
        timeout=10,
    )
    response.json.return_value = {"predictions": []}
    with pytest.raises(EmbeddingUnavailableError, match="Vertex AI"):
        embedding.embed("朝食", "RETRIEVAL_QUERY")


def test_gemini_requires_a_vertex_project():
    with pytest.raises(ValidationError, match="VERTEX_AI_PROJECT"):
        Settings(graph_search_backend="gemini", vertex_ai_project="")
