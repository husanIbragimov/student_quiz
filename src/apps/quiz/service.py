from src.apps.auth.models import User
from src.apps.auth.referral import app_link
from src.apps.quiz.exceptions import (
    ImageNotFoundError,
    QuestionNotFoundError,
    QuizNotFoundError,
    QuizNotReadyError,
    TooManyQuestionsError,
    WrongOrderError,
)
from src.apps.quiz.models import Option, Question, Quiz, QuizStatus
from src.apps.quiz.repository import QuizRepository
from src.apps.quiz.rules import MAX_QUESTIONS
from src.apps.quiz.schemas import (
    OrderIn,
    QuestionIn,
    QuestionOut,
    QuizCard,
    QuizCreate,
    QuizDetail,
    QuizFields,
    QuizHide,
    QuizOut,
    QuizUpdate,
)
from src.common.schemas import Page, PageParams
from src.common.utils import utcnow
from src.core.database import SessionDep


def share_url(quiz: Quiz, user: User) -> str:
    """The link credits whoever shares it, not only the author."""
    return app_link(f"t_{quiz.code}_{user.referral_code}")


class QuizService:
    """What an author does with their quizzes."""

    def __init__(self, session: SessionDep) -> None:
        self.session = session
        self.quizzes = QuizRepository(session)

    # ---------- Quiz ----------
    async def list(self, user: User, params: PageParams) -> Page[QuizOut]:
        quizzes, total = await self.quizzes.list_own(user.id, params)
        counts = await self.quizzes.count_questions(quiz.id for quiz in quizzes)
        items = [self._out(quiz, user, counts.get(quiz.id, 0)) for quiz in quizzes]
        return Page[QuizOut](items=items, total=total, page=params.page, size=params.size)

    async def get(self, quiz_id: int, user: User) -> QuizDetail:
        quiz = await self._get_own(quiz_id, user)
        questions = await self.quizzes.get_questions(quiz.id)
        out = self._out(quiz, user, len(questions))
        return QuizDetail(
            **out.model_dump(), questions=[QuestionOut.model_validate(q) for q in questions]
        )

    async def create(self, data: QuizCreate, user: User) -> QuizOut:
        quiz = await self.quizzes.create(author_id=user.id, **data.model_dump())
        await self.session.commit()
        return self._out(quiz, user, 0)

    async def update(self, quiz_id: int, data: QuizUpdate, user: User) -> QuizOut:
        quiz = await self._get_own(quiz_id, user, lock=True)
        await self.quizzes.update(quiz, data.changes())
        await self.session.commit()
        return await self._out_counted(quiz, user)

    async def delete(self, quiz_id: int, user: User) -> None:
        quiz = await self._get_own(quiz_id, user, lock=True)
        quiz.deleted_at = utcnow()  # results of those who solved it stay
        await self.session.commit()

    async def publish(self, quiz_id: int, user: User) -> QuizOut:
        quiz = await self._get_own(quiz_id, user, lock=True)
        questions = await self.quizzes.get_questions(quiz.id)
        if not questions or any(question.problems for question in questions):
            raise QuizNotReadyError
        quiz.status = QuizStatus.PUBLISHED
        await self.session.commit()
        return self._out(quiz, user, len(questions))

    # ---------- Questions ----------
    # Each of these locks the quiz, so its limits hold when requests come at once.
    async def add_question(self, quiz_id: int, data: QuestionIn, user: User) -> Question:
        quiz = await self._get_own(quiz_id, user, lock=True)
        counts = await self.quizzes.count_questions([quiz.id])
        if counts.get(quiz.id, 0) >= MAX_QUESTIONS:
            raise TooManyQuestionsError
        position = await self.quizzes.get_last_position(quiz.id) + 1
        question = Question(quiz_id=quiz.id, position=position)
        return await self._save_question(quiz, question, data, user)

    async def update_question(self, question_id: int, data: QuestionIn, user: User) -> Question:
        quiz, question = await self._get_own_question(question_id, user)
        return await self._save_question(quiz, question, data, user)

    async def delete_question(self, question_id: int, user: User) -> None:
        quiz, question = await self._get_own_question(question_id, user)
        if quiz.status == QuizStatus.PUBLISHED:
            counts = await self.quizzes.count_questions([quiz.id])
            if counts[quiz.id] == 1:
                raise QuizNotReadyError
        await self.session.delete(question)
        await self.session.commit()

    async def reorder(self, quiz_id: int, data: OrderIn, user: User) -> None:
        quiz = await self._get_own(quiz_id, user, lock=True)
        questions = {q.id: q for q in await self.quizzes.get_questions(quiz.id)}
        if sorted(data.ids) != sorted(questions):
            raise WrongOrderError
        for position, question_id in enumerate(data.ids, start=1):
            questions[question_id].position = position
        await self.session.commit()

    # ---------- Helpers ----------
    async def _get_own(self, quiz_id: int, user: User, lock: bool = False) -> Quiz:
        quiz = await self.quizzes.get_own(quiz_id, user.id, lock)
        if quiz is None:
            raise QuizNotFoundError
        return quiz

    async def _get_own_question(self, question_id: int, user: User) -> tuple[Quiz, Question]:
        quiz_id = await self.quizzes.get_question_quiz_id(question_id)
        quiz = quiz_id and await self.quizzes.get_own(quiz_id, user.id, lock=True)
        question = quiz and await self.quizzes.get_question(question_id)
        if not question:
            raise QuestionNotFoundError
        return quiz, question

    async def _save_question(
        self, quiz: Quiz, question: Question, data: QuestionIn, user: User
    ) -> Question:
        images = {item.image_id for item in [data, *data.options] if item.image_id is not None}
        if images and await self.quizzes.count_images(images, user.id) != len(images):
            raise ImageNotFoundError
        question.text, question.image_id = data.text, data.image_id
        question.ai_note = None  # the author has checked it
        question.options = [
            Option(position=position, **option.model_dump())
            for position, option in enumerate(data.options, start=1)
        ]
        if quiz.status == QuizStatus.PUBLISHED and question.problems:
            raise QuizNotReadyError
        self.session.add(question)
        await self.session.commit()
        return await self.quizzes.get_question(question.id)

    async def _out_counted(self, quiz: Quiz, user: User) -> QuizOut:
        counts = await self.quizzes.count_questions([quiz.id])
        return self._out(quiz, user, counts.get(quiz.id, 0))

    @staticmethod
    def _out(quiz: Quiz, user: User, question_count: int) -> QuizOut:
        fields = QuizFields.model_validate(quiz).model_dump()
        return QuizOut(**fields, question_count=question_count, share_url=share_url(quiz, user))


class PublicQuizService:
    """What everyone can see of other people's quizzes."""

    def __init__(self, session: SessionDep) -> None:
        self.quizzes = QuizRepository(session)

    async def list(
        self, user: User, params: PageParams, search: str | None, category_id: int | None
    ) -> Page[QuizCard]:
        quizzes, total = await self.quizzes.list_public(params, search, category_id)
        counts = await self.quizzes.count_questions(quiz.id for quiz in quizzes)
        items = [self._card(quiz, user, counts.get(quiz.id, 0)) for quiz in quizzes]
        return Page[QuizCard](items=items, total=total, page=params.page, size=params.size)

    async def get(self, code: str, user: User) -> QuizCard:
        quiz = await self.quizzes.get_available(code)
        if quiz is None:
            raise QuizNotFoundError
        counts = await self.quizzes.count_questions([quiz.id])
        return self._card(quiz, user, counts.get(quiz.id, 0))

    @staticmethod
    def _card(quiz: Quiz, user: User, question_count: int) -> QuizCard:
        rated = quiz.rating_count > 0
        return QuizCard(
            id=quiz.id,
            code=quiz.code,
            title=quiz.title,
            description=quiz.description,
            category=quiz.category,
            question_count=question_count,
            rating_avg=round(quiz.rating_sum / quiz.rating_count, 1) if rated else None,
            rating_count=quiz.rating_count,
            share_url=share_url(quiz, user),
            author_name=quiz.author.full_name if quiz.author else None,
            is_mine=quiz.author_id == user.id,
        )


class AdminQuizService:
    """Keeps unsuitable quizzes out of sight."""

    def __init__(self, session: SessionDep) -> None:
        self.session = session
        self.quizzes = QuizRepository(session)

    async def list(self, params: PageParams, search: str | None) -> Page[QuizFields]:
        quizzes, total = await self.quizzes.list_published(params, search)
        return Page[QuizFields](items=quizzes, total=total, page=params.page, size=params.size)

    async def hide(self, quiz_id: int, data: QuizHide) -> Quiz:
        quiz = await self.quizzes.get(quiz_id)
        if quiz is None:
            raise QuizNotFoundError
        quiz.is_hidden = data.is_hidden
        await self.session.commit()
        return quiz
