import logging
import re
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

from sqlalchemy import select, update

from src.apps.ai.models import Generation, GenerationStatus
from src.apps.ai.saving import NoQuestionsError, save_questions
from src.apps.category.models import Category
from src.common.utils import utcnow
from src.core.celery import celery_app
from src.core.config import settings
from src.core.database import worker_session
from src.integrations.claude.client import ClaudeError, claude_client
from src.integrations.claude.schemas import AiQuiz, AiResult
from src.services.documents import DocumentError, check_pdf, read_text
from src.services.storage import delete_file

logger = logging.getLogger(__name__)

PROMPT = (Path(__file__).parent / "prompt.md").read_text(encoding="utf-8")
LANGUAGES = {"uz": "Uzbek (Latin script)", "ru": "Russian", "en": "English"}
ACTIVE = [GenerationStatus.PENDING, GenerationStatus.PROCESSING]
STUCK_AFTER = timedelta(minutes=30)  # longer than the time limit of the task


@dataclass(frozen=True)
class Job:
    id: int
    request: str
    file_path: str | None


class GenerationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


@celery_app.task(soft_time_limit=1200, time_limit=1260)
def generate(generation_id: int) -> None:
    """Makes a quiz and saves it as a draft.

    No database connection is held while Claude works: that takes minutes.
    """
    job = claim(generation_id)
    if job is None:
        return
    error = None
    try:
        result = ask_claude(job)
        record_spending(job.id, result)
        if result.quiz is None:
            raise GenerationError(result.error or "ai_failed")
        save(job.id, result.quiz)
    except (DocumentError, GenerationError) as failure:
        error = failure.code
    except NoQuestionsError:
        error = "no_questions"
    except ClaudeError:
        error = "ai_failed"
    except Exception:  # also SoftTimeLimitExceeded
        logger.exception("Generation %s failed", job.id)
        error = "ai_failed"
    if error:
        fail(job.id, error)
    if job.file_path:
        delete_file(job.file_path, settings.PRIVATE_DIR)


@celery_app.task
def fail_stuck_generations() -> None:
    """Runs every 10 minutes (see beat_schedule): the user must not wait forever."""
    query = select(Generation).where(
        Generation.status.in_(ACTIVE), Generation.updated_at < utcnow() - STUCK_AFTER
    )
    with worker_session() as session:
        stuck = session.scalars(query.with_for_update(skip_locked=True)).all()
        files = [generation.file_path for generation in stuck if generation.file_path]
        for generation in stuck:
            mark_failed(generation, "interrupted")
    for path in files:
        delete_file(path, settings.PRIVATE_DIR)


# ---------- Steps ----------
def claim(generation_id: int) -> Job | None:
    """Takes the generation. Whoever comes second gets nothing, so Claude is paid once."""
    interrupted_file = None
    job = None
    with worker_session() as session:
        generation = session.get(Generation, generation_id, with_for_update=True)
        if generation is None or generation.status not in ACTIVE:
            return None
        if generation.status == GenerationStatus.PROCESSING or generation.user_id is None:
            # The worker died in the middle, or the user is deleted.
            interrupted_file = generation.file_path
            mark_failed(generation, "interrupted")
        else:
            generation.status = GenerationStatus.PROCESSING
            category = generation.category_id and session.get(Category, generation.category_id)
            job = Job(generation.id, build_request(generation, category), generation.file_path)
    if interrupted_file:
        delete_file(interrupted_file, settings.PRIVATE_DIR)
    return job


def ask_claude(job: Job) -> AiResult:
    if job.file_path is None:
        return claude_client.generate(PROMPT, job.request)
    path = settings.PRIVATE_DIR / job.file_path
    if path.suffix == ".pdf":
        check_pdf(path)
        request = f"{job.request}\n\nThe attached file is the document."
        return claude_client.generate(PROMPT, request, path.read_bytes())
    # The document must not be able to close its own tag.
    text = re.sub(r"<(/?)document", r"&lt;\1document", read_text(path), flags=re.IGNORECASE)
    return claude_client.generate(PROMPT, f"{job.request}\n\n<document>\n{text}\n</document>")


def build_request(generation: Generation, category: Category | None) -> str:
    parts = [
        f"Number of new questions: {generation.count}",
        f"Language: {LANGUAGES[generation.language]}",
    ]
    if category:
        parts.append(f"Subject: {category.name}\n{category.description}".strip())
    if generation.prompt:
        parts.append(f"The author's instructions:\n{generation.prompt}")
    return "\n\n".join(parts)


def record_spending(generation_id: int, result: AiResult) -> None:
    """Committed on its own: whatever happens next, the money is spent."""
    query = update(Generation).where(Generation.id == generation_id)
    with worker_session() as session:
        session.execute(
            query.values(
                model=result.model,
                input_tokens=result.input_tokens,
                output_tokens=result.output_tokens,
                cost_usd=result.cost_usd,
            )
        )


def save(generation_id: int, quiz: AiQuiz) -> None:
    with worker_session() as session:
        generation = session.get(Generation, generation_id, with_for_update=True)
        if generation.status != GenerationStatus.PROCESSING or generation.user_id is None:
            return  # given up on meanwhile
        save_questions(session, generation, quiz)
        generation.status, generation.file_path = GenerationStatus.DONE, None


def fail(generation_id: int, error: str) -> None:
    with worker_session() as session:
        generation = session.get(Generation, generation_id, with_for_update=True)
        if generation.status == GenerationStatus.PROCESSING:
            mark_failed(generation, error)


def mark_failed(generation: Generation, error: str) -> None:
    generation.status, generation.error_code = GenerationStatus.FAILED, error
    generation.file_path = None
