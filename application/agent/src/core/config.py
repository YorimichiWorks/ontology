from collections.abc import Callable
from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from infrastructure.id_token_provider import IdTokenProvider

# GOOGLE_API_KEY などは Google の SDK が os.environ から読むため、
# Settings の env_file ではなく load_dotenv で読み込む。
load_dotenv()


class GeminiConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    model: str = Field(default="gemini-2.5-flash", min_length=1)
    # 指定すると、そのロケーションの Vertex AI でモデルを呼ぶ(global など)。
    location: str | None = Field(default=None, pattern=r"^[a-z0-9-]+$")
    # 未指定ならモデルの既定値を使う。
    temperature: float | None = Field(default=None, ge=0, le=2)
    # Gemini 3 以降のモデルで指定できる。
    thinking_level: Literal["minimal", "low", "medium", "high"] | None = None


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    # JSON で指定する。
    gemini_config: GeminiConfig = Field(default_factory=GeminiConfig)

    mcp_url: str = "http://127.0.0.1:8000/mcp"
    mcp_access_token: SecretStr | None = None

    line_channel_secret: SecretStr | None = None
    line_channel_access_token: SecretStr | None = None
    # カンマ区切りの LINE userId
    line_allowed_user_ids: SecretStr | None = None
    # カンマ区切りの LINE groupId。未設定なら個別トークのみ受け付ける。
    line_allowed_group_ids: SecretStr | None = None

    # 設定すると Webhook は Agent Runtime を呼ぶ。
    agent_engine_name: str | None = None
    line_queue: str | None = None
    line_worker_url: str | None = None
    line_bucket: str | None = None
    k_service: str | None = None
    runtime_project: str | None = None
    runtime_location: str | None = None
    google_cloud_agent_engine_id: str | None = None
    # Prompt Management のプロンプト ID
    agent_prompt_id: str | None = None

    def require(self, name: str) -> str:
        value = getattr(self, name)
        if isinstance(value, SecretStr):
            value = value.get_secret_value()
        value = (value or "").strip()
        if not value:
            raise RuntimeError(f"{name.upper()} is required")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()


def mcp_connection() -> tuple[str, Callable[..., dict[str, str]]]:
    """MCP の URL と、呼び出しのたびに認証ヘッダーを返す関数を返す。"""
    settings = get_settings()
    url = settings.mcp_url.strip()
    parsed = urlsplit(url)
    local = parsed.hostname in {"localhost", "127.0.0.1", "::1"}
    if not parsed.hostname or not (
        parsed.scheme == "https" or (local and parsed.scheme == "http")
    ):
        raise ValueError("MCP_URL requires HTTPS outside localhost")
    secret = settings.mcp_access_token
    token = secret.get_secret_value().strip() if secret else ""
    if token:
        headers = {"Authorization": f"Bearer {token}"}
    elif local:
        headers = {}
    else:
        # backend は自身の URL を aud にした ID トークンを受け付ける。
        return url, IdTokenProvider(f"{parsed.scheme}://{parsed.netloc}")
    return url, lambda context=None: headers
