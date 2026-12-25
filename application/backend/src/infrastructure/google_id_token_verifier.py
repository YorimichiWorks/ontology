import time
from collections.abc import Callable

from google.auth.exceptions import GoogleAuthError, TransportError
from google.auth.transport import Response
from google.auth.transport.requests import Request
from google.oauth2 import id_token

from presentation.http.auth import IdTokenUnavailable, InvalidIdToken

_CERTS_TTL_SECONDS = 3600
# 接続と読み取りのそれぞれの上限。Cloud Run のリクエストの上限より短くする。
_CERTS_TIMEOUT_SECONDS = 5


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
        kwargs.setdefault("timeout", _CERTS_TIMEOUT_SECONDS)
        response = self._request(url, method=method, **kwargs)
        if response.status == 200:
            self._cache[url] = (self._clock() + _CERTS_TTL_SECONDS, response)
        return response


class GoogleIdTokenVerifier:
    """Google の公開鍵で ID トークンを検証し、クレームを返す。"""

    def __init__(
        self,
        audience: str,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._audience = audience
        self._request = _CachingRequest(clock)

    def verify(self, token: str) -> dict:
        """署名、有効期限、aud、iss を検証する。

        不正なら InvalidIdToken、公開鍵を取得できなければ IdTokenUnavailable。
        """
        try:
            return id_token.verify_oauth2_token(token, self._request, self._audience)
        # TransportError は GoogleAuthError の派生のため、先に捕捉する。
        except TransportError as e:
            raise IdTokenUnavailable(str(e)) from e
        except (ValueError, GoogleAuthError) as e:
            raise InvalidIdToken(str(e)) from e
