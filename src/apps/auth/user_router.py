from fastapi import APIRouter, Depends, status

from src.apps.auth.dependencies import AuthServiceDep, CurrentUser, Superuser, UserServiceDep
from src.apps.auth.schemas import (
    ChangePasswordIn,
    MeOut,
    ProfileUpdate,
    TokenPair,
    UserCreate,
    UserOut,
    UserUpdate,
)
from src.common.rate_limit import RateLimit
from src.common.schemas import Page, PageDep, SearchDep

router = APIRouter(prefix="/users", tags=["users"])


# ---------- Own profile ----------
@router.get("/me")
async def get_me(user: CurrentUser, service: UserServiceDep) -> MeOut:
    return await service.me(user)


@router.patch("/me")
async def update_me(data: ProfileUpdate, user: CurrentUser, service: UserServiceDep) -> MeOut:
    return await service.update_profile(user, data)


@router.post("/me/password", dependencies=[Depends(RateLimit(times=5, seconds=60))])
async def change_password(
    data: ChangePasswordIn, user: CurrentUser, service: AuthServiceDep
) -> TokenPair:
    return await service.change_password(user, data.old_password, data.new_password)


# ---------- Admin ----------
@router.get("")
async def list_users(
    admin: Superuser,
    params: PageDep,
    service: UserServiceDep,
    search: SearchDep = None,
) -> Page[UserOut]:
    return await service.list(params, search)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_user(data: UserCreate, admin: Superuser, service: UserServiceDep) -> UserOut:
    return await service.create(data)


@router.get("/{user_id}")
async def get_user(user_id: int, admin: Superuser, service: UserServiceDep) -> UserOut:
    return await service.get(user_id)


@router.patch("/{user_id}")
async def update_user(
    user_id: int, data: UserUpdate, admin: Superuser, service: UserServiceDep
) -> UserOut:
    return await service.update(user_id, data, admin)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(user_id: int, admin: Superuser, service: UserServiceDep) -> None:
    await service.delete(user_id, admin)
