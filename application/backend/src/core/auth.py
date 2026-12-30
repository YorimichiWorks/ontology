from cryptography.fernet import Fernet
from fastmcp.server.auth import AuthProvider, MultiAuth
from fastmcp.server.auth.providers.google import GoogleProvider
from key_value.aio.stores.firestore import (
    FirestoreStore,
    FirestoreV1CollectionSanitizationStrategy,
    FirestoreV1KeySanitizationStrategy,
)
from key_value.aio.wrappers.encryption import FernetEncryptionWrapper

from core.config import Settings
from infrastructure.google_id_token_verifier import GoogleIdTokenVerifier
from presentation.http.auth import IdTokenAuthenticator
from presentation.mcp.service_token_verifier import ServiceAccountTokenVerifier

_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def build_firestore_store(database: str) -> FirestoreStore:
    """Firestore の ID に使えない文字を含むキーも保存できるストアを作る。"""
    # CIMD のクライアント ID は URL のため、"/" を変換しないと保存・取得に失敗する。
    return FirestoreStore(
        database=database,
        key_sanitization_strategy=FirestoreV1KeySanitizationStrategy(),
        collection_sanitization_strategy=FirestoreV1CollectionSanitizationStrategy(),
    )


def build_auth(settings: Settings) -> AuthProvider | None:
    """OAuth の設定を組み立てる。認証なしはローカル起動の場合だけ許可する。"""
    if settings.google_client_id is None:
        if settings.host not in _LOOPBACK_HOSTS:
            raise ValueError("OAuth must be configured when listening on a non-loopback host")
        return None

    required = {
        "GOOGLE_CLIENT_SECRET": settings.google_client_secret,
        "AUTH_BASE_URL": settings.auth_base_url,
        "AUTH_ALLOWED_EMAILS": settings.auth_allowed_emails,
        "AUTH_SIGNING_KEY": settings.auth_signing_key,
        "AUTH_STORAGE_KEY": settings.auth_storage_key,
        "FIRESTORE_DATABASE": settings.firestore_database,
    }
    missing = [name for name, value in required.items() if not value]
    if missing:
        raise ValueError(f"Missing OAuth settings: {', '.join(missing)}")

    # Cloud Run のインスタンスは入れ替わるため、登録情報とトークンは Firestore に置く。
    storage = FernetEncryptionWrapper(
        build_firestore_store(settings.firestore_database),
        fernet=Fernet(settings.auth_storage_key.get_secret_value()),
    )
    provider = GoogleProvider(
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret.get_secret_value(),
        base_url=settings.auth_base_url,
        required_scopes=["openid", "email"],
        jwt_signing_key=settings.auth_signing_key.get_secret_value(),
        client_storage=storage,
        allowed_client_redirect_uris=settings.auth_allowed_redirect_uris,
    )
    if not settings.auth_service_account_emails:
        return provider
    # agent はブラウザで OAuth できないため、この backend 向けの ID トークンも受け付ける。
    service_accounts = ServiceAccountTokenVerifier(
        GoogleIdTokenVerifier(settings.auth_base_url.rstrip("/")),
        settings.auth_service_account_emails,
        provider.required_scopes,
    )
    return MultiAuth(server=provider, verifiers=[service_accounts])


def build_id_token_authenticator(settings: Settings) -> IdTokenAuthenticator:
    """frontend からの REST 呼び出しの認証を組み立てる。設定が欠けていれば起動しない。"""
    required = {
        "ID_TOKEN_AUDIENCE": settings.id_token_audience,
        "FRONTEND_ORIGIN": settings.frontend_origin,
        "AUTH_ALLOWED_EMAILS": settings.auth_allowed_emails,
    }
    missing = [name for name, value in required.items() if not value]
    if missing:
        raise ValueError(f"Missing REST API settings: {', '.join(missing)}")
    verifier = GoogleIdTokenVerifier(settings.id_token_audience)
    return IdTokenAuthenticator(
        verifier, settings.auth_allowed_emails, settings.auth_service_account_emails
    )
