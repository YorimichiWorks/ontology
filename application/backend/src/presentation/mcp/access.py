from collections.abc import Sequence

from fastmcp.server.auth import AuthCheck, AuthContext

# サービスアカウント(agent)に許可するツール。読み取りだけにする。
_SERVICE_ACCOUNT_TOOLS = frozenset({"search_graph", "list_tags", "list_notes", "list_sources"})


def allow_emails(
    allowed_emails: list[str], service_account_emails: Sequence[str] = ()
) -> AuthCheck:
    """確認済みメールアドレスが許可リストにある利用者だけを通す。

    サービスアカウントは読み取りのツールだけを通す。利用者の許可リストにも
    含まれていても、読み取りに限る。
    """
    allowed = {email.lower() for email in allowed_emails}
    service_accounts = {email.lower() for email in service_account_emails}

    def check(context: AuthContext) -> bool:
        if context.token is None:
            return False
        claims = context.token.claims
        if str(claims.get("email_verified")).lower() != "true":
            return False
        email = str(claims.get("email")).lower()
        if email in service_accounts:
            return context.component.name in _SERVICE_ACCOUNT_TOOLS
        return email in allowed

    return check
