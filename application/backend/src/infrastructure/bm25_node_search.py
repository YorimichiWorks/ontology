import re
import unicodedata
from collections import Counter
from math import log1p

from domain.knowledge_graph.entities.node import Node
from infrastructure.neo4j_store.neo4j_search_repository import Neo4jSearchRepository

# 長い本文の一致より、名前の一致を優先する。
_NAME_WEIGHT = 3.0


def _words(name: str) -> list[str]:
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", name).casefold())


def _bigrams(word: str) -> list[str]:
    return [word[index : index + 2] for index in range(len(word) - 1)]


def _terms(text: str) -> Counter[str]:
    return Counter(term for word in _words(text) for term in [*word, *_bigrams(word)])


def _scores(texts: dict[str, str], query: set[str]) -> dict[str, float]:
    """一致する語がある文章だけの BM25 の点数を返す。空の文章は母数に含めない。"""
    documents = {key: counts for key, text in texts.items() if (counts := _terms(text))}
    if not documents:
        return {}

    average_length = sum(counts.total() for counts in documents.values()) / len(documents)
    frequencies = Counter(term for counts in documents.values() for term in counts.keys() & query)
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
    return scores


class Bm25NodeSearch:
    def __init__(self, repository: Neo4jSearchRepository) -> None:
        self._repository = repository

    def search(self, name: str, limit: int) -> list[Node]:
        query = {term for word in _words(name) for term in (_bigrams(word) or [word])}
        if not query:
            return []

        documents = self._repository.list_search_documents()
        name_scores = _scores({key: name for key, (name, _) in documents.items()}, query)
        text_scores = _scores({key: text for key, (_, text) in documents.items()}, query)
        scores = {
            key: _NAME_WEIGHT * name_scores.get(key, 0.0) + text_scores.get(key, 0.0)
            for key in name_scores.keys() | text_scores.keys()
        }
        keys = sorted(scores, key=lambda key: (-scores[key], documents[key][0], key))
        return self._repository.find_by_keys(keys[:limit])
