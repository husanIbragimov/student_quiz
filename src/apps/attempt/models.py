from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.common.models import BaseModel


class AttemptStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    FINISHED = "finished"


class Attempt(BaseModel):
    """One go at a quiz. It keeps its own copy of the questions, so later edits change nothing."""

    __tablename__ = "attempts"
    __table_args__ = (
        Index(
            "uq_attempts_in_progress",
            "quiz_id",
            "user_id",
            unique=True,
            postgresql_where=text("status = 'in_progress'"),
        ),
    )

    quiz_id: Mapped[int | None] = mapped_column(ForeignKey("quizzes.id", ondelete="SET NULL"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(20), default=AttemptStatus.IN_PROGRESS)
    quiz_title: Mapped[str] = mapped_column(String(200))
    # {"questions": [{id, text, image, options: [{id, text, image, is_correct}]}]}
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB)
    answers: Mapped[dict[str, list[int]]] = mapped_column(JSONB, default=dict)  # by question id
    total: Mapped[int]
    correct_count: Mapped[int | None]
    percent: Mapped[int | None]
    grade: Mapped[int | None]
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class QuizRating(BaseModel):
    __tablename__ = "quiz_ratings"
    __table_args__ = (UniqueConstraint("quiz_id", "user_id"),)

    quiz_id: Mapped[int] = mapped_column(ForeignKey("quizzes.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    value: Mapped[int]
