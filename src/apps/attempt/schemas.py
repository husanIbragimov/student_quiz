from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field

from src.apps.attempt.models import AttemptStatus
from src.common.schemas import Schema


class AnswerIn(Schema):
    option_ids: Annotated[list[int], Field(max_length=10)]


class RatingIn(Schema):
    value: Annotated[int, Field(ge=1, le=5)]


class RatingOut(Schema):
    rating_avg: float
    rating_count: int


# ---------- In progress: never add the right answers here ----------
class OptionOut(Schema):
    id: int
    text: str
    image: str | None


class QuestionOut(Schema):
    id: int
    text: str
    image: str | None
    multiple: bool  # more than one option is right
    options: list[OptionOut]


class AttemptOut(Schema):
    id: int
    status: Literal[AttemptStatus.IN_PROGRESS]
    quiz_title: str
    questions: list[QuestionOut]
    answers: dict[str, list[int]]


# ---------- Finished ----------
class ResultOptionOut(OptionOut):
    is_correct: bool


class ResultQuestionOut(QuestionOut):
    options: list[ResultOptionOut]


class ResultQuiz(Schema):
    id: int
    code: str
    share_url: str
    can_rate: bool
    my_rating: int | None


class ResultOut(Schema):
    id: int
    status: Literal[AttemptStatus.FINISHED]
    quiz_title: str
    questions: list[ResultQuestionOut]
    answers: dict[str, list[int]]
    total: int
    correct_count: int
    percent: int
    grade: int
    finished_at: datetime
    quiz: ResultQuiz | None  # null when the quiz is no longer available


AnyAttemptOut = Annotated[AttemptOut | ResultOut, Field(discriminator="status")]


class HistoryItem(Schema):
    id: int
    status: AttemptStatus
    quiz_title: str
    total: int
    correct_count: int | None
    percent: int | None
    grade: int | None
    created_at: datetime
    finished_at: datetime | None
