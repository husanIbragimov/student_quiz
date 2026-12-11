from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from src.common.models import BaseModel


class User(BaseModel):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(320), unique=True)
    full_name: Mapped[str] = mapped_column(String(150), default="")
    # Empty for users who only sign in with Google.
    hashed_password: Mapped[str | None] = mapped_column(String(255))
    google_id: Mapped[str | None] = mapped_column(String(255), unique=True)
    is_active: Mapped[bool] = mapped_column(default=True)
    is_verified: Mapped[bool] = mapped_column(default=False)
    is_superuser: Mapped[bool] = mapped_column(default=False)
    # Raising it revokes every token issued before.
    token_version: Mapped[int] = mapped_column(default=0)
