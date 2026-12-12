import asyncio
import time
from collections.abc import Callable

from google.auth.transport import Response
from google.auth.transport.requests import Request
from google.oauth2 import id_token

_CERTS_TTL_SECONDS = 3600


class Unauthorized(Exception):
    """トークンがない、不正、期限切れ、または許可されていない利用者。"""


class _CachingRequest:
    """Google の公開鍵の取得結果を一定時間使い回す。

    ID トークンの検証のたびに公開鍵を取得すると、画像 1 枚ごとに外部通信が発生する。
    """

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._request = Request()
        self._clock = clock
        self._cache: dict[str, tuple[float, Response]] = {}

    def __call__(self, url: str, method: str = "GET", **kwargs) -> Response:
        cached = self._cache.get(url)
        if cached is not None and self._clock() < cached[0]:
            return cached[1]
        response = self._request(url, method=method, **kwargs)
        if response.status == 200:
            self._cache[url] = (self._clock() + _CERTS_TTL_SECONDS, response)
        return response


class IdTokenAuthenticator:
    """Google の ID トークンを検証し、許可メールの利用者だけを通す。"""

    def __init__(self, audience: str, allowed_emails: list[str]) -> None:
        self._audience = audience
        self._allowed = {email.lower() for email in allowed_emails}
        self._request = _CachingRequest()

    async def authenticate(self, authorization: str | None) -> str:
        """Authorization ヘッダーの値を検証し、利用者のメールアドレスを返す。"""
        scheme, _, token = (authorization or "").partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            raise Unauthorized("missing bearer token")
        # 検証は同期処理で、公開鍵の取得で待つことがあるため、イベントループを止めない。
        claims = await asyncio.to_thread(self._verify, token.strip())
        if claims.get("email_verified") is not True:
            raise Unauthorized("email is not verified")
        email = str(claims.get("email", "")).lower()
        if email not in self._allowed:
            raise Unauthorized("email is not allowed")
        return email

    def _verify(self, token: str) -> dict:
        try:
            return id_token.verify_oauth2_token(token, self._request, self._audience)
        except ValueError as e:
            # 署名、有効期限、aud、iss のいずれかが不正な場合
            raise Unauthorized("invalid token") from e
