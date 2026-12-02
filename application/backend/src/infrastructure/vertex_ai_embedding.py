from math import hypot, isfinite
from urllib.parse import quote

import google.auth
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import AuthorizedSession
from requests import RequestException

from domain.knowledge_graph.errors import EmbeddingUnavailableError


class VertexAiEmbedding:
    def __init__(self, project: str, location: str, model: str) -> None:
        host = "aiplatform" if location == "global" else f"{location}-aiplatform"
        self._url = (
            f"https://{host}.googleapis.com/v1/projects/{quote(project, safe='')}"
            f"/locations/{location}/publishers/google/models/{quote(model, safe='')}:predict"
        )
        self._session: AuthorizedSession | None = None

    def embed(self, text: str, task_type: str) -> tuple[float, ...]:
        try:
            if self._session is None:
                credentials, _ = google.auth.default(
                    scopes=["https://www.googleapis.com/auth/cloud-platform"]
                )
                self._session = AuthorizedSession(credentials, refresh_timeout=10)
            response = self._session.post(
                self._url,
                json={"instances": [{"content": text, "task_type": task_type}]},
                timeout=10,
            )
            response.raise_for_status()
            values = response.json()["predictions"][0]["embeddings"]["values"]
            norm = hypot(*values)
            if not isfinite(norm) or norm == 0:
                raise ValueError("invalid embedding norm")
            return tuple(value / norm for value in values)
        except (GoogleAuthError, RequestException, LookupError, ValueError, TypeError) as exc:
            raise EmbeddingUnavailableError("Failed to generate embeddings with Vertex AI") from exc
