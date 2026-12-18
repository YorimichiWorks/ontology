import asyncio

from fastmcp.server.auth import AccessToken, TokenVerifier

from presentation.http.auth import IdTokenVerifier, InvalidIdToken


class ServiceAccountTokenVerifier(TokenVerifier):
    """許可したサービスアカウントの ID トークンを、MCP のアクセストークンとして受け付ける。"""

    def __init__(
        self,
        verifier: IdTokenVerifier,
        service_account_emails: list[str],
        scopes: list[str],
    ) -> None:
        super().__init__()
        self._verifier = verifier
        self._allowed = {email.lower() for email in service_account_emails}
        # OAuth と併用するため、OAuth が要求するスコープを持つものとして扱う。
        self._scopes = scopes

    async def verify_token(self, token: str) -> AccessToken | None:
        # 検証は同期処理で、公開鍵の取得で待つことがあるため、イベントループを止めない。
        try:
            claims = await asyncio.to_thread(self._verifier.verify, token)
        except InvalidIdToken:
            return None
        email = str(claims.get("email", "")).lower()
        if claims.get("email_verified") is not True or email not in self._allowed:
            return None
        return AccessToken(
            token=token,
            client_id=email,
            scopes=list(self._scopes),
            expires_at=claims.get("exp"),
            claims=claims,
        )
