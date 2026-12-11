from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import defer

from src.apps.attempt.models import Attempt, AttemptStatus, QuizRating
from src.apps.quiz.models import Quiz
from src.common.repository import BaseRepository
from src.common.schemas import PageParams


class AttemptRepository(BaseRepository[Attempt]):
    model = Attempt

    async def get_own(self, attempt_id: int, user_id: int, lock: bool = False) -> Attempt | None:
        query = select(Attempt).where(Attempt.id == attempt_id, Attempt.user_id == user_id)
        return await self.session.scalar(query.with_for_update() if lock else query)

    async def get_in_progress(self, quiz_id: int, user_id: int) -> Attempt | None:
        return await self.get_by(quiz_id=quiz_id, user_id=user_id, status=AttemptStatus.IN_PROGRESS)

    async def list_own(self, user_id: int, params: PageParams) -> tuple[Sequence[Attempt], int]:
        query = (
            select(Attempt)
            .where(Attempt.user_id == user_id)
            .options(defer(Attempt.snapshot), defer(Attempt.answers))  # big and not shown
            .order_by(Attempt.id.desc())
        )
        return await self.paginate(query, params)

    # ---------- Rating ----------
    async def lock_quiz(self, quiz_id: int) -> Quiz | None:
        query = select(Quiz).where(Quiz.id == quiz_id, Quiz.deleted_at.is_(None))
        return await self.session.scalar(query.with_for_update())

    async def get_rating(self, quiz_id: int, user_id: int) -> int | None:
        return await self.session.scalar(
            select(QuizRating.value).filter_by(quiz_id=quiz_id, user_id=user_id)
        )

    async def set_rating(self, quiz_id: int, user_id: int, value: int) -> None:
        query = insert(QuizRating).values(quiz_id=quiz_id, user_id=user_id, value=value)
        await self.session.execute(
            query.on_conflict_do_update(
                index_elements=["quiz_id", "user_id"], set_={"value": value}
            )
        )
