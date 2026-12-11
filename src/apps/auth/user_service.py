from src.apps.auth.exceptions import EmailTakenError, SelfActionError, UserNotFoundError
from src.apps.auth.models import User
from src.apps.auth.referral import app_link
from src.apps.auth.repository import UserRepository
from src.apps.auth.schemas import MeOut, ProfileUpdate, UserCreate, UserOut, UserUpdate
from src.common.schemas import Page, PageParams
from src.core.database import SessionDep
from src.services.password import hash_password


class UserService:
    def __init__(self, session: SessionDep) -> None:
        self.session = session
        self.users = UserRepository(session)

    async def list(self, params: PageParams, search: str | None) -> Page[UserOut]:
        users, total = await self.users.list(params, search)
        return Page[UserOut](items=users, total=total, page=params.page, size=params.size)

    async def get(self, user_id: int) -> User:
        user = await self.users.get(user_id)
        if user is None:
            raise UserNotFoundError
        return user

    async def create(self, data: UserCreate) -> User:
        """Creates a verified user on behalf of an admin."""
        if await self.users.exists(email=data.email):
            raise EmailTakenError
        values = data.model_dump(exclude={"password"})
        user = await self.users.create(
            **values, hashed_password=await hash_password(data.password), is_verified=True
        )
        await self.session.commit()
        return user

    async def update(self, user_id: int, data: UserUpdate, admin: User) -> User:
        changes = data.changes()
        if user_id == admin.id and not changes.keys() <= {"full_name"}:
            raise SelfActionError  # an admin must not lock themselves out
        user = await self.users.update(await self.get(user_id), changes)
        await self.session.commit()
        return user

    async def me(self, user: User) -> MeOut:
        profile = UserOut.model_validate(user).model_dump()
        return MeOut(
            **profile,
            language=user.language,
            theme=user.theme,
            referral_link=app_link(f"r_{user.referral_code}"),
            referral_count=await self.users.count_referrals(user.id),
        )

    async def update_profile(self, user: User, data: ProfileUpdate) -> MeOut:
        user = await self.users.update(user, data.changes())
        await self.session.commit()
        return await self.me(user)

    async def delete(self, user_id: int, admin: User) -> None:
        if user_id == admin.id:
            raise SelfActionError
        await self.users.delete(await self.get(user_id))
        await self.session.commit()
