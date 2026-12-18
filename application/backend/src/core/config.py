from functools import lru_cache

from pydantic import Field, PositiveFloat, PositiveInt, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from core.logging_config import LogLevel
from domain.knowledge_graph.limits import MAX_HOPS


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "ontology-backend"
    app_env: str = "local"
    debug: bool = False
    # DEBUG はアプリのロガーにだけ適用する
    log_level: LogLevel = "INFO"
    host: str = "127.0.0.1"
    port: int = 8000
    mcp_path: str = "/mcp"
    # リクエストボディの上限(バイト)。MCP は長い文字列を受け取るため大きくする。
    # 小さくしすぎると、入力の上限内のリクエストも 413 になる。
    mcp_max_body_bytes: PositiveInt = 1024 * 1024
    http_max_body_bytes: PositiveInt = 64 * 1024  # MCP 以外(OAuth など)
    # 画像 5 MiB に multipart の余白を加えた値
    transcription_max_body_bytes: PositiveInt = 6 * 1024 * 1024
    transcript_format_max_body_bytes: PositiveInt = 16 * 1024 * 1024
    # ノート・資料の更新。本文 20,000 文字(最大 4 バイト)とリレーションが収まる値
    knowledge_max_body_bytes: PositiveInt = 256 * 1024

    # frontend からの REST 呼び出し。CORS で許可するオリジンと、ID トークンの aud
    frontend_origin: str | None = None
    id_token_audience: str | None = None

    google_client_id: str | None = None
    google_client_secret: SecretStr | None = None
    auth_base_url: str | None = None
    auth_allowed_emails: list[str] = []
    # MCP クライアントが認証結果を受け取る URL。ここにないものは登録・認可を拒否する。
    auth_allowed_redirect_uris: list[str] = [
        "https://chatgpt.com/connector/oauth/*",
        "https://chatgpt.com/connector_platform_oauth_redirect",
    ]
    # MCP を読み取り専用で呼べるサービスアカウント(agent)。ID トークンで認証する
    auth_service_account_emails: list[str] = []
    auth_rate_limit_per_minute: PositiveInt = 20
    auth_register_limit_per_minute: PositiveInt = 30  # 全接続元の合計
    auth_signing_key: SecretStr | None = None
    auth_storage_key: SecretStr | None = None
    firestore_database: str | None = None

    # LINE の Messaging API。Webhook の署名検証と返信に使う。両方未設定なら Webhook を公開しない
    line_channel_secret: SecretStr | None = None
    line_channel_access_token: SecretStr | None = None

    neo4j_uri: str | None = None
    neo4j_username: str = "neo4j"
    neo4j_password: SecretStr | None = None
    neo4j_database: str = "neo4j"

    document_ai_project_id: str | None = None
    document_ai_location: str = "us"
    document_ai_processor_id: str | None = None
    # Cloud Run のタイムアウト(60 秒)より短くする
    document_ai_timeout_seconds: PositiveFloat = 30
    # backend 全体の同時呼び出し数。超えたら 429 を返す
    document_ai_max_concurrency: PositiveInt = 8

    # 認識結果の JSON と整形した本文を保存するバケット。未設定なら保存しない
    document_ai_archive_bucket: str | None = None

    # search_graph が起点ノードからたどるホップ数
    graph_search_hops: int = Field(default=1, ge=1, le=MAX_HOPS)


@lru_cache
def get_settings() -> Settings:
    return Settings()
