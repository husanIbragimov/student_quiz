from decimal import Decimal
from enum import StrEnum

from sqlalchemy import ForeignKey, Index, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.common.models import BaseModel


class GenerationStatus(StrEnum):
    PENDING = "pending"  # in the queue
    PROCESSING = "processing"
    DONE = "done"
    FAILED = "failed"


class Generation(BaseModel):
    """A request to make a quiz with AI. Kept for good: limits and spending are counted here."""

    __tablename__ = "ai_generations"
    __table_args__ = (
        Index("ix_ai_generations_user_id_created_at", "user_id", "created_at"),
        Index("ix_ai_generations_created_at", "created_at"),
    )

    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    # The quiz to add to; after success, the quiz the questions are in.
    quiz_id: Mapped[int | None] = mapped_column(ForeignKey("quizzes.id", ondelete="SET NULL"))
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL")
    )
    prompt: Mapped[str] = mapped_column(Text, default="")
    count: Mapped[int]  # how many new questions to write
    language: Mapped[str] = mapped_column(String(2))
    file_path: Mapped[str | None] = mapped_column(String(255))  # path inside PRIVATE_DIR
    file_name: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(10), default=GenerationStatus.PENDING)
    error_code: Mapped[str | None] = mapped_column(String(30))
    created_count: Mapped[int] = mapped_column(default=0)
    skipped_count: Mapped[int] = mapped_column(default=0)
    model: Mapped[str | None] = mapped_column(String(100))
    input_tokens: Mapped[int] = mapped_column(default=0)
    output_tokens: Mapped[int] = mapped_column(default=0)
    cost_usd: Mapped[Decimal] = mapped_column(Numeric(10, 6), default=Decimal(0))
