from sqlalchemy.exc import IntegrityError

from src.apps.attempt.exceptions import (
    AttemptFinishedError,
    AttemptNotFoundError,
    CannotRateError,
    WrongAnswerError,
)
from src.apps.attempt.models import Attempt, AttemptStatus
from src.apps.attempt.repository import AttemptRepository
from src.apps.attempt.schemas import (
    AnswerIn,
    AttemptOut,
    HistoryItem,
    RatingIn,
    RatingOut,
    ResultOut,
    ResultQuiz,
)
from src.apps.attempt.scoring import right_options, score
from src.apps.auth.models import User
from src.apps.quiz.exceptions import QuizNotFoundError
from src.apps.quiz.models import Question, Quiz, QuizStatus
from src.apps.quiz.repository import QuizRepository
from src.apps.quiz.service import share_url
from src.common.schemas import Page, PageParams
from src.common.utils import utcnow
from src.core.database import SessionDep


class AttemptService:
    def __init__(self, session: SessionDep) -> None:
        self.session = session
        self.attempts = AttemptRepository(session)
        self.quizzes = QuizRepository(session)

    # ---------- Solving ----------
    async def start(self, code: str, user: User) -> AttemptOut:
        """Starts an attempt, or continues the unfinished one."""
        quiz = await self.quizzes.get_available(code)
        if quiz is None:
            raise QuizNotFoundError
        attempt = await self.attempts.get_in_progress(quiz.id, user.id)
        if attempt is None:
            attempt = await self._create(quiz, user)
        return self._out(attempt)

    async def answer(self, attempt_id: int, question_id: int, data: AnswerIn, user: User) -> None:
        # The lock keeps answers sent at the same time from overwriting each other.
        attempt = await self._get_own(attempt_id, user, lock=True)
        if attempt.status == AttemptStatus.FINISHED:
            raise AttemptFinishedError
        questions = {question["id"]: question for question in attempt.snapshot["questions"]}
        question = questions.get(question_id)
        chosen = set(data.option_ids)
        if (
            question is None
            or len(chosen) != len(data.option_ids)
            or not chosen <= {option["id"] for option in question["options"]}
            or (len(chosen) > 1 and len(right_options(question)) == 1)
        ):
            raise WrongAnswerError
        # A new dict: SQLAlchemy does not notice changes inside the old one.
        attempt.answers = attempt.answers | {str(question_id): data.option_ids}
        await self.session.commit()

    async def finish(self, attempt_id: int, user: User) -> ResultOut:
        attempt = await self._get_own(attempt_id, user, lock=True)
        if attempt.status != AttemptStatus.FINISHED:
            result = score(attempt.snapshot, attempt.answers)
            attempt.status = AttemptStatus.FINISHED
            attempt.correct_count = result.correct
            attempt.percent = result.percent
            attempt.grade = result.grade
            attempt.finished_at = utcnow()
            await self.session.commit()
        return await self._result(attempt, user)

    # ---------- History ----------
    async def history(self, user: User, params: PageParams) -> Page[HistoryItem]:
        attempts, total = await self.attempts.list_own(user.id, params)
        return Page[HistoryItem](items=attempts, total=total, page=params.page, size=params.size)

    async def get(self, attempt_id: int, user: User) -> AttemptOut | ResultOut:
        attempt = await self._get_own(attempt_id, user)
        if attempt.status == AttemptStatus.FINISHED:
            return await self._result(attempt, user)
        return self._out(attempt)

    # ---------- Rating ----------
    async def rate(self, quiz_id: int, data: RatingIn, user: User) -> RatingOut:
        quiz = await self.attempts.lock_quiz(quiz_id)
        if quiz is None:
            raise QuizNotFoundError
        if quiz.author_id == user.id or not await self.attempts.exists(
            quiz_id=quiz.id, user_id=user.id, status=AttemptStatus.FINISHED
        ):
            raise CannotRateError
        old = await self.attempts.get_rating(quiz.id, user.id)
        await self.attempts.set_rating(quiz.id, user.id, data.value)
        quiz.rating_sum += data.value - (old or 0)
        quiz.rating_count += old is None
        await self.session.commit()
        return RatingOut(
            rating_avg=round(quiz.rating_sum / quiz.rating_count, 1),
            rating_count=quiz.rating_count,
        )

    # ---------- Helpers ----------
    async def _get_own(self, attempt_id: int, user: User, lock: bool = False) -> Attempt:
        attempt = await self.attempts.get_own(attempt_id, user.id, lock)
        if attempt is None:
            raise AttemptNotFoundError
        return attempt

    async def _create(self, quiz: Quiz, user: User) -> Attempt:
        questions = await self.quizzes.get_questions(quiz.id)
        try:
            async with self.session.begin_nested():
                attempt = await self.attempts.create(
                    quiz_id=quiz.id,
                    user_id=user.id,
                    quiz_title=quiz.title,
                    snapshot={"questions": [self._copy(question) for question in questions]},
                    total=len(questions),
                )
        except IntegrityError:
            # "Start" was pressed twice: the other request has created the attempt.
            attempt = await self.attempts.get_in_progress(quiz.id, user.id)
            if attempt is None:
                raise
        await self.session.commit()
        return attempt

    @staticmethod
    def _copy(question: Question) -> dict:
        return {
            "id": question.id,
            "text": question.text,
            "image": question.image_url,
            "options": [
                {
                    "id": option.id,
                    "text": option.text,
                    "image": option.image_url,
                    "is_correct": option.is_correct,
                }
                for option in question.options
            ],
        }

    @staticmethod
    def _questions(attempt: Attempt) -> list[dict]:
        return [
            question | {"multiple": len(right_options(question)) > 1}
            for question in attempt.snapshot["questions"]
        ]

    def _out(self, attempt: Attempt) -> AttemptOut:
        return AttemptOut(
            id=attempt.id,
            status=attempt.status,
            quiz_title=attempt.quiz_title,
            questions=self._questions(attempt),
            answers=attempt.answers,
        )

    async def _result(self, attempt: Attempt, user: User) -> ResultOut:
        return ResultOut(
            id=attempt.id,
            status=attempt.status,
            quiz_title=attempt.quiz_title,
            questions=self._questions(attempt),
            answers=attempt.answers,
            total=attempt.total,
            correct_count=attempt.correct_count,
            percent=attempt.percent,
            grade=attempt.grade,
            finished_at=attempt.finished_at,
            quiz=await self._result_quiz(attempt, user),
        )

    async def _result_quiz(self, attempt: Attempt, user: User) -> ResultQuiz | None:
        quiz = attempt.quiz_id and await self.quizzes.get(attempt.quiz_id)
        if not quiz or quiz.deleted_at or quiz.is_hidden or quiz.status != QuizStatus.PUBLISHED:
            return None
        return ResultQuiz(
            id=quiz.id,
            code=quiz.code,
            share_url=share_url(quiz, user),
            can_rate=quiz.author_id != user.id,
            my_rating=await self.attempts.get_rating(quiz.id, user.id),
        )
