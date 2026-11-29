from fastmcp.server.auth import AuthCheck, AuthContext


def allow_emails(allowed_emails: list[str]) -> AuthCheck:
    """確認済みメールアドレスが許可リストにある利用者だけを通す。"""
    allowed = {email.lower() for email in allowed_emails}

    def check(context: AuthContext) -> bool:
        if context.token is None:
            return False
        claims = context.token.claims
        if str(claims.get("email_verified")).lower() != "true":
            return False
        return str(claims.get("email")).lower() in allowed

    return check
