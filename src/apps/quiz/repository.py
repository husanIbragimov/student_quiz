from collections.abc import Iterable, Sequence

from sqlalchemy import Select, func, select
from sqlalchemy.orm import selectinload

from src.apps.file.models import File
from src.apps.quiz.models import Option, Question, Quiz, QuizStatus, Visibility
from src.common.repository import BaseRepository
from src.common.schemas import PageParams


class QuizRepository(BaseRepository[Quiz]):
    model = Quiz

    # ---------- Author ----------
    async def get_own(self, quiz_id: int, user_id: int, lock: bool = False) -> Quiz | None:
        query = self._own(user_id).where(Quiz.id == quiz_id)
        return await self.session.scalar(query.with_for_update() if lock else query)

    async def list_own(self, user_id: int, params: PageParams) -> tuple[Sequence[Quiz], int]:
        return await self.paginate(self._own(user_id).order_by(Quiz.id.desc()), params)

    def _own(self, user_id: int) -> Select:
        return select(Quiz).where(Quiz.author_id == user_id, Quiz.deleted_at.is_(None))

    # ---------- Everyone ----------
    async def get_available(self, code: str) -> Quiz | None:
        return await self.session.scalar(self._available().where(Quiz.code == code))

    async def list_public(
        self, params: PageParams, search: str | None, category_id: int | None
    ) -> tuple[Sequence[Quiz], int]:
        query = self._available().where(Quiz.visibility == Visibility.PUBLIC)
        if search:
            query = query.where(Quiz.title.icontains(search, autoescape=True))
        if category_id is not None:
            query = query.where(Quiz.category_id == category_id)
        return await self.paginate(query.order_by(Quiz.id.desc()), params)

    def _available(self) -> Select:
        return (
            select(Quiz)
            .where(
                Quiz.status == QuizStatus.PUBLISHED,
                Quiz.is_hidden.is_(False),
                Quiz.deleted_at.is_(None),
            )
            .options(selectinload(Quiz.author), selectinload(Quiz.category))
        )

    async def list_published(
        self, params: PageParams, search: str | None
    ) -> tuple[Sequence[Quiz], int]:
        """For admins: hidden quizzes and those with only a link too."""
        query = select(Quiz).where(Quiz.status == QuizStatus.PUBLISHED, Quiz.deleted_at.is_(None))
        if search:
            query = query.where(Quiz.title.icontains(search, autoescape=True))
        return await self.paginate(query.order_by(Quiz.id.desc()), params)

    # ---------- Questions ----------
    async def get_questions(self, quiz_id: int) -> Sequence[Question]:
        query = self._questions().where(Question.quiz_id == quiz_id)
        return (await self.session.scalars(query.order_by(Question.position, Question.id))).all()

    async def get_question(self, question_id: int) -> Question | None:
        return await self.session.scalar(self._questions().where(Question.id == question_id))

    def _questions(self) -> Select:
        return (
            select(Question)
            .options(
                selectinload(Question.image),
                selectinload(Question.options).selectinload(Option.image),
            )
            # Saved objects are read again, with their images.
            .execution_options(populate_existing=True)
        )

    async def get_question_quiz_id(self, question_id: int) -> int | None:
        return await self.session.scalar(select(Question.quiz_id).where(Question.id == question_id))

    async def count_questions(self, quiz_ids: Iterable[int]) -> dict[int, int]:
        query = (
            select(Question.quiz_id, func.count())
            .where(Question.quiz_id.in_(quiz_ids))
            .group_by(Question.quiz_id)
        )
        return dict((await self.session.execute(query)).all())

    async def get_last_position(self, quiz_id: int) -> int:
        query = select(func.max(Question.position)).where(Question.quiz_id == quiz_id)
        return await self.session.scalar(query) or 0

    async def count_images(self, ids: set[int], user_id: int) -> int:
        """How many of `ids` are images uploaded by the user."""
        query = select(func.count()).where(
            File.id.in_(ids), File.uploaded_by_id == user_id, File.path.startswith("images/")
        )
        return await self.session.scalar(query) or 0
