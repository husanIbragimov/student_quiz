from datetime import datetime
from typing import Annotated

from fastapi import Form
from pydantic import AfterValidator

from src.apps.ai.models import GenerationStatus
from src.apps.quiz.schemas import check_text
from src.common.schemas import Schema

MAX_PROMPT = 2000
MAX_NEW_QUESTIONS = 50
DEFAULT_NEW_QUESTIONS = 20

Prompt = Annotated[str, Form(max_length=MAX_PROMPT), AfterValidator(check_text)]
Count = Annotated[int, Form(ge=1, le=MAX_NEW_QUESTIONS)]


class GenerationOut(Schema):
    id: int
    status: GenerationStatus
    error_code: str | None
    quiz_id: int | None
    file_name: str | None
    created_count: int
    skipped_count: int
    created_at: datetime


class LimitsOut(Schema):
    """Nulls mean there is no limit."""

    daily_limit: int | None
    left: int | None
