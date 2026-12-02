from functools import lru_cache
from typing import Annotated, Literal

from pydantic import PositiveInt, SecretStr, StringConstraints, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "ontology-backend"
    app_env: str = "local"
    debug: bool = False
    host: str = "127.0.0.1"
    port: int = 8000
    mcp_path: str = "/mcp"
    # リクエストボディの上限(バイト)。MCP は資料の原文を受け取るため大きくする。
    # 小さくしすぎると、入力の上限内の原文も 413 になる。
    mcp_max_body_bytes: PositiveInt = 1024 * 1024
    http_max_body_bytes: PositiveInt = 64 * 1024  # MCP 以外(OAuth など)

    google_client_id: str | None = None
    google_client_secret: SecretStr | None = None
    auth_base_url: str | None = None
    auth_allowed_emails: list[str] = []
    # MCP クライアントが認証結果を受け取る URL。ここにないものは登録・認可を拒否する。
    auth_allowed_redirect_uris: list[str] = [
        "https://chatgpt.com/connector/oauth/*",
        "https://chatgpt.com/connector_platform_oauth_redirect",
    ]
    auth_rate_limit_per_minute: PositiveInt = 20
    auth_register_limit_per_minute: PositiveInt = 30  # 全接続元の合計
    auth_signing_key: SecretStr | None = None
    auth_storage_key: SecretStr | None = None
    firestore_database: str | None = None

    neo4j_uri: str | None = None
    neo4j_username: str = "neo4j"
    neo4j_password: SecretStr | None = None
    neo4j_database: str = "neo4j"

    graph_search_backend: Literal["bm25", "gemini"] = "bm25"
    vertex_ai_project: str | None = None
    vertex_ai_location: Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]+$")] = "us-central1"
    gemini_embedding_model: Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9._-]+$")] = (
        "gemini-embedding-001"
    )

    @model_validator(mode="after")
    def validate_graph_search(self) -> "Settings":
        if self.graph_search_backend == "gemini" and not (
            self.vertex_ai_project and self.vertex_ai_project.strip()
        ):
            raise ValueError("VERTEX_AI_PROJECT must be set for Gemini graph search")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
