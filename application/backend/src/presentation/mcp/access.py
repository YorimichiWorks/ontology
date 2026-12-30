from collections.abc import Sequence

from fastmcp.server.auth import AuthCheck, AuthContext

from presentation.auth.access_policy import AccessPolicy, Role, verified_email

# サービスアカウント(agent)に許可するツール。読み取りだけにする。
_SERVICE_ACCOUNT_TOOLS = frozenset({"search_graph", "list_tags", "list_notes", "list_sources"})


def allow_emails(
    allowed_emails: list[str], service_account_emails: Sequence[str] = ()
) -> AuthCheck:
    """確認済みメールアドレスが許可リストにある利用者だけを通す。

    サービスアカウントは読み取りのツールだけを通す。利用者の許可リストにも
    含まれていても、読み取りに限る。
    """
    policy = AccessPolicy(allowed_emails, service_account_emails)

    def check(context: AuthContext) -> bool:
        if context.token is None:
            return False
        role = policy.role(verified_email(context.token.claims, allow_string_true=True))
        if role is Role.AGENT:
            return (
                context.component is not None and context.component.name in _SERVICE_ACCOUNT_TOOLS
            )
        return role is Role.USER

    return check
