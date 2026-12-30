from fastapi import APIRouter, Depends
from pydantic import BaseModel

from presentation.http.auth import IdTokenAuthenticator
from presentation.http.paths import ME_PATH
from presentation.http.require_user import require_user


class CurrentUser(BaseModel):
    email: str


def register_me_route(router: APIRouter, authenticator: IdTokenAuthenticator) -> None:
    @router.get(ME_PATH)
    async def me(email: str = Depends(require_user(authenticator))) -> CurrentUser:
        return CurrentUser(email=email)
