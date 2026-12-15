"""Compose 専用。外部の鍵配信と Firestore をプロセス内で代替する。"""

import json
import os
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from cryptography import x509
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from google.auth import crypt, jwt
from key_value.aio.stores.memory import MemoryStore

import main
from core.config import get_settings


def issue_identity():
    now = datetime.now(UTC)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "review")])
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now)
        .not_valid_after(now + timedelta(hours=1))
        .sign(key, hashes.SHA256())
    )
    settings = get_settings()
    token = jwt.encode(
        crypt.RSASigner(key, key_id="review"),
        {
            "iss": "https://accounts.google.com",
            "aud": settings.id_token_audience,
            "sub": "review",
            "iat": int(now.timestamp()),
            "exp": int(now.timestamp()) + 1800,
            "email": "review@example.invalid",
            "email_verified": True,
        },
    )
    pem = cert.public_bytes(serialization.Encoding.PEM).decode()
    return token, json.dumps({"review": pem}).encode()


if __name__ == "__main__":
    os.environ.update(
        AUTH_STORAGE_KEY=Fernet.generate_key().decode(),
        AUTH_SIGNING_KEY=secrets.token_hex(32),
        GOOGLE_CLIENT_SECRET=secrets.token_hex(32),
    )
    token, keys = issue_identity()
    Path("/tmp/review.jwt").write_bytes(token)
    with (
        patch("core.auth.build_firestore_store", return_value=MemoryStore()),
        patch(
            "infrastructure.google_id_token_verifier.Request",
            return_value=lambda *args, **kwargs: SimpleNamespace(status=200, data=keys),
        ),
    ):
        main.main()
