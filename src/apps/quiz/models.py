from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.apps.auth.models import User
from src.apps.auth.referral import QUIZ_CODE_LENGTH, generate_code
from src.apps.category.models import Category
from src.apps.file.models import File
from src.apps.quiz.rules import question_problems
from src.common.models import BaseModel


class Visibility(StrEnum):
    LINK = "link"  # only people with the link
    PUBLIC = "public"  # also in the global list


class QuizStatus(StrEnum):
    DRAFT = "draft"
    PUBLISHED = "published"


class AiNote(StrEnum):
    """What the author should check in a question made with AI."""

    GENERATED = "generated"  # AI wrote the question
    COMPLETED = "completed"  # AI added the answer or options to a question from a file
    IMAGE_MISSING = "image_missing"  # the question relies on an image of the file


class WithImage:
    """For models with `image_id` and `image`."""

    @property
    def image_url(self) -> str | None:
        return self.image.url if self.image_id else None


class Quiz(BaseModel):
    __tablename__ = "quizzes"
    __table_args__ = (
        # Trigram index: keeps ILIKE '%text%' fast on big tables.
        Index(
            "ix_quizzes_title_trgm",
            "title",
            postgresql_using="gin",
            postgresql_ops={"title": "gin_trgm_ops"},
        ),
    )

    code: Mapped[str] = mapped_column(
        String(QUIZ_CODE_LENGTH), unique=True, default=lambda: generate_code(QUIZ_CODE_LENGTH)
    )
    author_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    visibility: Mapped[str] = mapped_column(String(10), default=Visibility.LINK)
    status: Mapped[str] = mapped_column(String(10), default=QuizStatus.DRAFT)
    is_hidden: Mapped[bool] = mapped_column(default=False)  # by an admin
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Kept here so that lists do not have to add ratings up.
    rating_sum: Mapped[int] = mapped_column(default=0)
    rating_count: Mapped[int] = mapped_column(default=0)

    author: Mapped[User | None] = relationship(lazy="raise")
    category: Mapped[Category | None] = relationship(lazy="raise")


class Question(WithImage, BaseModel):
    __tablename__ = "questions"

    quiz_id: Mapped[int] = mapped_column(ForeignKey("quizzes.id", ondelete="CASCADE"), index=True)
    position: Mapped[int]
    text: Mapped[str] = mapped_column(Text)
    image_id: Mapped[int | None] = mapped_column(ForeignKey("files.id", ondelete="SET NULL"))
    ai_note: Mapped[str | None] = mapped_column(String(20))

    image: Mapped[File | None] = relationship(lazy="raise")
    options: Mapped[list["Option"]] = relationship(
        lazy="raise", order_by="Option.position", cascade="all, delete-orphan"
    )

    @property
    def problems(self) -> list[str]:
        return question_problems(self)


class Option(WithImage, BaseModel):
    __tablename__ = "options"

    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int]
    text: Mapped[str] = mapped_column(Text)
    image_id: Mapped[int | None] = mapped_column(ForeignKey("files.id", ondelete="SET NULL"))
    is_correct: Mapped[bool] = mapped_column(default=False)

    image: Mapped[File | None] = relationship(lazy="raise")
