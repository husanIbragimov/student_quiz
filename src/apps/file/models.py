from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from src.common.models import BaseModel


class File(BaseModel):
    """An uploaded file. The file itself is in media/, the table keeps its path."""

    __tablename__ = "files"

    path: Mapped[str] = mapped_column(String(255), unique=True)  # path inside media/
    original_name: Mapped[str] = mapped_column(String(255))
    size: Mapped[int]  # bytes
    uploaded_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )

    @property
    def url(self) -> str:
        return f"/media/{self.path}"
