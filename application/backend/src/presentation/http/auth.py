import asyncio
from typing import Protocol

from presentation.auth.access_policy import AccessPolicy, Role, verified_email


class Unauthorized(Exception):
    """認証に失敗した。トークンがない、不正、期限切れ、または利用が許可されていない。"""


class Forbidden(Unauthorized):
    """トークンは正しいが、利用が許可されていない利用者。"""


class InvalidIdToken(Exception):
    """署名、有効期限、aud、iss のいずれかが不正な ID トークン。"""


class IdTokenUnavailable(Exception):
    """公開鍵を取得できず、ID トークンの正否を判定できない。"""


class IdTokenVerifier(Protocol):
    def verify(self, token: str) -> dict:
        """ID トークンを検証してクレームを返す。

        不正なら InvalidIdToken、判定できなければ IdTokenUnavailable。
        """
        ...


class IdTokenAuthenticator:
    """ID トークンの検証結果から、許可メールの利用者だけを通す。"""

    def __init__(
        self,
        verifier: IdTokenVerifier,
        allowed_emails: list[str],
        service_account_emails: list[str] | None = None,
    ) -> None:
        self._verifier = verifier
        self._policy = AccessPolicy(allowed_emails, service_account_emails or ())

    async def authenticate(self, authorization: str | None) -> str:
        """Authorization ヘッダーの値を検証し、利用者のメールアドレスを返す。"""
        scheme, _, token = (authorization or "").partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            raise Unauthorized("missing bearer token")
        # 検証は同期処理で、公開鍵の取得で待つことがあるため、イベントループを止めない。
        try:
            claims = await asyncio.to_thread(self._verifier.verify, token.strip())
        except InvalidIdToken as e:
            raise Unauthorized("invalid token") from e
        email = verified_email(claims)
        if email is None or self._policy.role(email) is not Role.USER:
            raise Forbidden("verified user required")
        return email
