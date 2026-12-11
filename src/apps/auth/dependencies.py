from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.apps.auth.auth_service import AuthService
from src.apps.auth.models import User
from src.apps.auth.user_service import UserService
from src.common.rate_limit import RateLimit
from src.core.exceptions import ForbiddenError, UnauthorizedError

AuthServiceDep = Annotated[AuthService, Depends()]
UserServiceDep = Annotated[UserService, Depends()]

bearer = HTTPBearer(auto_error=False)
BearerDep = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]


async def get_current_user(credentials: BearerDep, service: AuthServiceDep) -> User:
    if credentials is None:
        raise UnauthorizedError
    return await service.authenticate(credentials.credentials)


CurrentUser = Annotated[User, Depends(get_current_user)]


async def get_superuser(user: CurrentUser) -> User:
    if not user.is_superuser:
        raise ForbiddenError
    return user


Superuser = Annotated[User, Depends(get_superuser)]


class UserRateLimit(RateLimit):
    """Counts requests of each signed-in user, not of each IP."""

    async def __call__(self, request: Request, user: CurrentUser) -> None:
        await self.check(request, f"user:{user.id}")
