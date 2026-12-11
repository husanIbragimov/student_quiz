from sqlalchemy import BigInteger, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from src.apps.auth.referral import generate_referral_code
from src.common.models import BaseModel


class User(BaseModel):
    __tablename__ = "users"

    # Telegram users have no email.
    email: Mapped[str | None] = mapped_column(String(320), unique=True)
    telegram_id: Mapped[int | None] = mapped_column(BigInteger, unique=True)
    username: Mapped[str | None] = mapped_column(String(64))
    full_name: Mapped[str] = mapped_column(String(150), default="")
    # Empty for users who only sign in with Google.
    hashed_password: Mapped[str | None] = mapped_column(String(255))
    google_id: Mapped[str | None] = mapped_column(String(255), unique=True)
    is_active: Mapped[bool] = mapped_column(default=True)
    is_verified: Mapped[bool] = mapped_column(default=False)
    is_superuser: Mapped[bool] = mapped_column(default=False)
    # Raising it revokes every token issued before.
    token_version: Mapped[int] = mapped_column(default=0)
    language: Mapped[str] = mapped_column(String(2), default="uz")
    theme: Mapped[str] = mapped_column(String(10), default="system")
    referral_code: Mapped[str] = mapped_column(
        String(8), unique=True, default=generate_referral_code
    )
    referred_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
