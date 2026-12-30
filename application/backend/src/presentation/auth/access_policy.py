from collections.abc import Sequence
from enum import Enum, auto


class Role(Enum):
    USER = auto()
    AGENT = auto()


def verified_email(claims: dict, *, allow_string_true: bool = False) -> str | None:
    """検証済みトークンから確認済みメールを取り出す。OAuth のみ文字列も許容する。"""
    verified = claims.get("email_verified")
    if verified is not True and not (
        allow_string_true and isinstance(verified, str) and verified.lower() == "true"
    ):
        return None
    email = claims.get("email")
    return email.lower() if isinstance(email, str) and email.strip() else None


class AccessPolicy:
    def __init__(self, users: Sequence[str], agents: Sequence[str] = ()) -> None:
        self._users = {email.lower() for email in users}
        self._agents = {email.lower() for email in agents}

    def role(self, email: str | None) -> Role | None:
        # 両方に登録されている場合も、より権限の小さい Agent として扱う。
        if email in self._agents:
            return Role.AGENT
        if email in self._users:
            return Role.USER
        return None
