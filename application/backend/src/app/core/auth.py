from cryptography.fernet import Fernet
from fastmcp.server.auth.providers.google import GoogleProvider
from key_value.aio.stores.firestore import FirestoreStore
from key_value.aio.wrappers.encryption import FernetEncryptionWrapper

from app.core.config import Settings

_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def build_auth(settings: Settings) -> GoogleProvider | None:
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
        FirestoreStore(database=settings.firestore_database),
        fernet=Fernet(settings.auth_storage_key.get_secret_value()),
    )
    return GoogleProvider(
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret.get_secret_value(),
        base_url=settings.auth_base_url,
        required_scopes=["openid", "email"],
        jwt_signing_key=settings.auth_signing_key.get_secret_value(),
        client_storage=storage,
    )
