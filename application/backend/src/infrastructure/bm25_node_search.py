import re
import unicodedata
from collections import Counter
from math import log1p

from domain.knowledge_graph.entities.node import Node
from infrastructure.neo4j_graph_repository import Neo4jGraphRepository


def _words(name: str) -> list[str]:
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", name).casefold())


def _bigrams(word: str) -> list[str]:
    return [word[index : index + 2] for index in range(len(word) - 1)]


class Bm25NodeSearch:
    def __init__(self, repository: Neo4jGraphRepository) -> None:
        self._repository = repository

    def search(self, name: str, limit: int) -> list[Node]:
        query = {term for word in _words(name) for term in (_bigrams(word) or [word])}
        if not query:
            return []

        names = self._repository.list_search_names()
        documents = {
            key: Counter(term for word in _words(title) for term in [*word, *_bigrams(word)])
            for key, title in names.items()
        }
        if not documents:
            return []

        average_length = sum(counts.total() for counts in documents.values()) / len(documents)
        frequencies = Counter(
            term for counts in documents.values() for term in counts.keys() & query
        )
        weights = {
            term: log1p((len(documents) - count + 0.5) / (count + 0.5))
            for term, count in frequencies.items()
        }
        scores = {}
        for key, counts in documents.items():
            matches = counts.keys() & query
            if matches:
                normalization = 1.2 * (0.25 + 0.75 * counts.total() / average_length)
                scores[key] = sum(
                    weights[term] * counts[term] * 2.2 / (counts[term] + normalization)
                    for term in sorted(matches)
                )
        keys = sorted(scores, key=lambda key: (-scores[key], names[key], key))
        return self._repository.find_by_keys(keys[:limit])
