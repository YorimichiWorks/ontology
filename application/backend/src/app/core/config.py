from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "ontology-backend"
    app_env: str = "local"
    debug: bool = False
    host: str = "127.0.0.1"
    port: int = 8000
    mcp_path: str = "/mcp"


@lru_cache
def get_settings() -> Settings:
    return Settings()
