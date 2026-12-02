from array import array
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
        self._document_vectors: dict[str, array] = {}
        self._lock = Lock()

    def search(self, name: str, limit: int) -> list[Node]:
        scores = {}
        # Keep the graph snapshot and cache in sync across concurrent searches.
        with self._lock:
            names = {
                key: title
                for key, title in self._repository.list_search_names().items()
                if title.strip()
            }
            for removed in self._document_vectors.keys() - set(names.values()):
                del self._document_vectors[removed]
            if not names:
                return []

            query = self._embedding.embed(name, "RETRIEVAL_QUERY")
            for key, title in names.items():
                document = self._document_vectors.get(title)
                if document is None:
                    document = array("d", self._embedding.embed(title, "RETRIEVAL_DOCUMENT"))
                    if len(query) == len(document):
                        self._document_vectors[title] = document
                if len(query) != len(document):
                    raise EmbeddingUnavailableError(
                        "Vertex AI returned inconsistent embedding dimensions"
                    )
                similarity = fsum(a * b for a, b in zip(query, document, strict=True))
                if similarity > 0:
                    scores[key] = similarity

        keys = sorted(scores, key=lambda key: (-scores[key], names[key], key))
        return self._repository.find_by_keys(keys[:limit])
