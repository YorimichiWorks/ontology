from functools import lru_cache

from pydantic import PositiveInt, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "ontology-backend"
    app_env: str = "local"
    debug: bool = False
    host: str = "127.0.0.1"
    port: int = 8000
    mcp_path: str = "/mcp"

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
    auth_signing_key: SecretStr | None = None
    auth_storage_key: SecretStr | None = None
    firestore_database: str | None = None

    neo4j_uri: str | None = None
    neo4j_username: str = "neo4j"
    neo4j_password: SecretStr | None = None
    neo4j_database: str = "neo4j"


@lru_cache
def get_settings() -> Settings:
    return Settings()
