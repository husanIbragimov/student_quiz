from enum import StrEnum

from sqlalchemy import String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.common.models import BaseModel


class ContentKind(StrEnum):
    GUIDE = "guide"
    TERMS = "terms"
    PRIVACY = "privacy"


class ContentPage(BaseModel):
    """A text of the guide or of a legal page. Markdown in every language: {"uz": ..., ...}."""

    __tablename__ = "content_pages"

    kind: Mapped[str] = mapped_column(String(20), index=True)
    position: Mapped[int] = mapped_column(default=0)
    title: Mapped[dict[str, str]] = mapped_column(JSONB)
    body: Mapped[dict[str, str]] = mapped_column(JSONB)
