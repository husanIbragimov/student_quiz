from collections.abc import Sequence

from sqlalchemy import func, or_, select

from src.apps.auth.models import User
from src.apps.quiz.models import Quiz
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

    async def get_quiz_author(self, quiz_code: str) -> User | None:
        query = select(User).join(Quiz, Quiz.author_id == User.id).where(Quiz.code == quiz_code)
        return await self.session.scalar(query)
