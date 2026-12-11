from collections.abc import Sequence

from sqlalchemy import func, or_, select

from src.apps.auth.models import User
from src.common.repository import BaseRepository
from src.common.schemas import PageParams


class UserRepository(BaseRepository[User]):
    model = User

    async def list(
        self, params: PageParams, search: str | None = None
    ) -> tuple[Sequence[User], int]:
        query = select(User).order_by(User.id.desc())
        if search:
            query = query.where(
                or_(
                    User.email.icontains(search, autoescape=True),
                    User.full_name.icontains(search, autoescape=True),
                )
            )
        return await self.paginate(query, params)

    async def count_referrals(self, user_id: int) -> int:
        query = select(func.count()).where(User.referred_by_id == user_id)
        return await self.session.scalar(query) or 0
