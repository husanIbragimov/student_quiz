import asyncio
import logging

from fastapi import UploadFile
from kombu.exceptions import OperationalError

from src.apps.ai.exceptions import (
    AiUnavailableError,
    DailyLimitError,
    GenerationInProgressError,
    GenerationNotFoundError,
    NothingToGenerateError,
    QuizPublishedError,
)
from src.apps.ai.models import Generation, GenerationStatus
from src.apps.ai.repository import GenerationRepository
from src.apps.ai.schemas import GenerationOut, LimitsOut
from src.apps.ai.tasks import generate
from src.apps.auth.models import User
from src.apps.category.exceptions import CategoryNotFoundError
from src.apps.category.models import Category
from src.apps.quiz.exceptions import QuizNotFoundError, TooManyQuestionsError
from src.apps.quiz.models import QuizStatus
from src.apps.quiz.repository import QuizRepository
from src.apps.quiz.rules import MAX_QUESTIONS
from src.common.schemas import Page, PageParams
from src.core.config import settings
from src.core.database import SessionDep
from src.integrations.claude.client import claude_client
from src.services.storage import GENERATION_TYPES, delete_file, save_file

logger = logging.getLogger(__name__)

FOLDER = "generations"


class GenerationService:
    def __init__(self, session: SessionDep) -> None:
        self.session = session
        self.generations = GenerationRepository(session)
        self.quizzes = QuizRepository(session)

    async def create(
        self,
        user: User,
        file: UploadFile | None,
        prompt: str,
        category_id: int | None,
        quiz_id: int | None,
        count: int,
        language: str | None,
    ) -> Generation:
        prompt = prompt.strip()
        if not (file or prompt or category_id is not None):
            raise NothingToGenerateError
        if category_id is not None and await self.session.get(Category, category_id) is None:
            raise CategoryNotFoundError
        if quiz_id is not None:
            await self._check_quiz(quiz_id, user)
        await self._check_limits(user)

        path = None
        if file:
            path = await save_file(
                file, FOLDER, GENERATION_TYPES, settings.MAX_FILE_MB, settings.PRIVATE_DIR
            )
        try:
            generation = await self.generations.create(
                user_id=user.id,
                quiz_id=quiz_id,
                category_id=category_id,
                prompt=prompt,
                count=count,
                language=language or user.language,
                file_path=path,
                file_name=(file.filename or "").replace("\x00", "")[:255] if file else None,
            )
            await self.session.commit()
        except Exception:
            if path:
                delete_file(path, settings.PRIVATE_DIR)
            raise
        await self._queue(generation)
        return generation

    async def get(self, generation_id: int, user: User) -> Generation:
        generation = await self.generations.get_own(generation_id, user.id)
        if generation is None:
            raise GenerationNotFoundError
        return generation

    async def list(self, user: User, params: PageParams) -> Page[GenerationOut]:
        items, total = await self.generations.list_own(user.id, params)
        return Page[GenerationOut](items=items, total=total, page=params.page, size=params.size)

    async def limits(self, user: User) -> LimitsOut:
        if user.is_superuser:
            return LimitsOut(daily_limit=None, left=None)
        used = await self.generations.count_today(user.id)
        limit = settings.AI_DAILY_LIMIT
        return LimitsOut(daily_limit=limit, left=max(0, limit - used))

    # ---------- Helpers ----------
    async def _check_quiz(self, quiz_id: int, user: User) -> None:
        quiz = await self.quizzes.get_own(quiz_id, user.id)
        if quiz is None:
            raise QuizNotFoundError
        if quiz.status == QuizStatus.PUBLISHED:
            raise QuizPublishedError
        counts = await self.quizzes.count_questions([quiz.id])
        if counts.get(quiz.id, 0) >= MAX_QUESTIONS:
            raise TooManyQuestionsError

    async def _check_limits(self, user: User) -> None:
        if not claude_client.is_configured:
            logger.error("ANTHROPIC_API_KEY is not set")
            raise AiUnavailableError
        await self.generations.lock_user(user.id)
        if await self.generations.is_busy(user.id):
            raise GenerationInProgressError
        if (await self.limits(user)).left == 0:
            raise DailyLimitError
        if await self.generations.spent_today() >= settings.AI_DAILY_BUDGET_USD:
            logger.error("The daily AI budget is spent")
            raise AiUnavailableError

    async def _queue(self, generation: Generation) -> None:
        try:
            # Publishing is blocking network I/O, so it runs in a thread.
            await asyncio.to_thread(generate.delay, generation.id)
        except OperationalError as error:
            logger.exception("Generation %s was not queued", generation.id)
            path, generation.file_path = generation.file_path, None
            generation.status, generation.error_code = GenerationStatus.FAILED, "ai_failed"
            await self.session.commit()
            if path:
                delete_file(path, settings.PRIVATE_DIR)
            raise AiUnavailableError from error
