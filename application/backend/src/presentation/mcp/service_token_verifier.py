import asyncio

import structlog
from fastmcp.server.auth import AccessToken, TokenVerifier

from presentation.auth.access_policy import AccessPolicy, Role, verified_email
from presentation.http.auth import IdTokenUnavailable, IdTokenVerifier, InvalidIdToken

logger = structlog.get_logger(__name__)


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
        self._policy = AccessPolicy(users=(), agents=service_account_emails)
        # OAuth と併用するため、OAuth が要求するスコープを持つものとして扱う。
        self._scopes = scopes

    async def verify_token(self, token: str) -> AccessToken | None:
        # 検証は同期処理で、公開鍵の取得で待つことがあるため、イベントループを止めない。
        try:
            claims = await asyncio.to_thread(self._verifier.verify, token)
        except InvalidIdToken:
            return None
        except IdTokenUnavailable as e:
            # MCP の認証は 503 を返せないため、401 にして原因をログに残す。
            logger.warning("id_token_verification_unavailable", cause=type(e.__cause__).__name__)
            return None
        email = verified_email(claims)
        if email is None or self._policy.role(email) is not Role.AGENT:
            return None
        return AccessToken(
            token=token,
            client_id=email,
            scopes=list(self._scopes),
            expires_at=claims.get("exp"),
            claims=claims,
        )
