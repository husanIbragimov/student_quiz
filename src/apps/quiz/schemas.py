import re
from typing import Annotated

from pydantic import AfterValidator, Field, StringConstraints

from src.apps.quiz.models import AiNote, QuizStatus, Visibility
from src.apps.quiz.rules import MAX_OPTIONS
from src.common.schemas import PatchSchema, Schema

# LaTeX commands that put links, attributes or CSS into the page.
FORBIDDEN_LATEX = re.compile(
    r"\\(href|url|html\w*|class|cssId|csname|style|includegraphics)(?![a-zA-Z])"
)


def check_text(value: str) -> str:
    if "\x00" in value:
        raise ValueError("Text must not contain a null character")
    return value


def check_rich_text(value: str) -> str:
    """Rich text is a plain string with LaTeX formulas inside $...$."""
    if FORBIDDEN_LATEX.search(value):
        raise ValueError("This LaTeX command is not allowed")
    return check_text(value)


RichText = Annotated[str, StringConstraints(max_length=5000), AfterValidator(check_rich_text)]
Title = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    AfterValidator(check_text),
]
Description = Annotated[str, StringConstraints(max_length=2000), AfterValidator(check_text)]


# ---------- Author ----------
class QuizCreate(Schema):
    title: Title
    description: Description = ""
    category_id: int | None = None
    visibility: Visibility = Visibility.LINK


class QuizUpdate(PatchSchema):
    title: Title = None
    description: Description = None
    category_id: int | None = None  # null removes the category
    visibility: Visibility = None


class OptionIn(Schema):
    text: RichText = ""
    image_id: int | None = None
    is_correct: bool = False


class QuestionIn(Schema):
    # A draft may be incomplete: see rules.py for what publishing requires.
    text: RichText = ""
    image_id: int | None = None
    options: Annotated[list[OptionIn], Field(max_length=MAX_OPTIONS)] = []


class OrderIn(Schema):
    ids: list[int]


class OptionOut(Schema):
    id: int
    text: str
    image_id: int | None
    image: str | None = Field(validation_alias="image_url")
    is_correct: bool


class QuestionOut(Schema):
    id: int
    text: str
    image_id: int | None
    image: str | None = Field(validation_alias="image_url")
    options: list[OptionOut]
    problems: list[str]
    ai_note: AiNote | None


class QuizFields(Schema):
    id: int
    code: str
    title: str
    description: str
    category_id: int | None
    visibility: Visibility
    status: QuizStatus
    is_hidden: bool


class QuizOut(QuizFields):
    question_count: int
    share_url: str


class QuizDetail(QuizOut):
    questions: list[QuestionOut]


# ---------- Admin ----------
class QuizHide(Schema):
    is_hidden: bool


# ---------- Everyone ----------
class CategoryBrief(Schema):
    id: int
    name: str


class QuizCard(Schema):
    """What anyone may see before solving. Never add questions or answers here."""

    id: int
    code: str
    title: str
    description: str
    category: CategoryBrief | None
    question_count: int
    rating_avg: float | None
    rating_count: int
    share_url: str
    author_name: str | None
    is_mine: bool
