from google.auth.transport.requests import Request
from google.oauth2 import id_token


class IdTokenProvider:
    """実行中のサービスアカウントの ID トークンを、認証ヘッダーにして返す。"""

    def __init__(self, audience: str) -> None:
        self._audience = audience
        self._request = Request()
        self._credentials = None

    def __call__(self, context: object = None) -> dict[str, str]:
        # 認証情報の取得は通信を伴うため、最初の呼び出しまで行わない。
        if self._credentials is None:
            self._credentials = id_token.fetch_id_token_credentials(
                self._audience, request=self._request
            )
        # 期限が近づくと valid が False になるため、その場合だけ取り直す。
        if not self._credentials.valid:
            self._credentials.refresh(self._request)
        return {"Authorization": f"Bearer {self._credentials.token}"}
