from functools import lru_cache
from math import fsum
from threading import Lock

from domain.knowledge_graph.entities.node import Node
from domain.knowledge_graph.errors import EmbeddingUnavailableError
from infrastructure.neo4j_graph_repository import Neo4jGraphRepository
from infrastructure.vertex_ai_embedding import VertexAiEmbedding


class GeminiNodeSearch:
    def __init__(self, repository: Neo4jGraphRepository, embedding: VertexAiEmbedding) -> None:
        self._repository = repository
        self._embedding = embedding
        self._document_vector = lru_cache(maxsize=8192)(self._embed_document)
        self._lock = Lock()

    def _embed_document(self, name: str) -> tuple[float, ...]:
        return self._embedding.embed(name, "RETRIEVAL_DOCUMENT")

    def search(self, name: str, limit: int) -> list[Node]:
        names = {
            key: title
            for key, title in self._repository.list_search_names().items()
            if title.strip()
        }
        if not names:
            return []

        scores = {}
        # Share the Vertex session and avoid duplicate requests on concurrent cache misses.
        with self._lock:
            query = self._embedding.embed(name, "RETRIEVAL_QUERY")
            for key, title in names.items():
                document = self._document_vector(title)
                if len(query) != len(document):
                    raise EmbeddingUnavailableError(
                        "Vertex AI returned inconsistent embedding dimensions"
                    )
                similarity = fsum(a * b for a, b in zip(query, document, strict=True))
                if similarity > 0:
                    scores[key] = similarity

        keys = sorted(scores, key=lambda key: (-scores[key], names[key], key))
        return self._repository.find_by_keys(keys[:limit])
