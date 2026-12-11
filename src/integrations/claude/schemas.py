from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict


class AiModel(BaseModel):
    model_config = ConfigDict(extra="forbid")  # structured outputs require it in the schema


class AiOption(AiModel):
    text: str
    is_correct: bool


class AiQuestion(AiModel):
    text: str
    options: list[AiOption]
    note: Literal["original", "generated", "completed", "image_missing"]


class AiQuiz(AiModel):
    title: str
    questions: list[AiQuestion]


@dataclass(frozen=True)
class AiResult:
    """A billed answer. When `quiz` is None, `error` says why."""

    quiz: AiQuiz | None
    error: str | None  # refused | ai_failed
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal
