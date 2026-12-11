from datetime import timedelta
from enum import StrEnum
from typing import Any
from uuid import uuid4

import jwt

from src.common.utils import utcnow
from src.core.config import settings
from src.core.exceptions import UnauthorizedError

ALGORITHM = "HS256"


class TokenType(StrEnum):
    ACCESS = "access"
    REFRESH = "refresh"
    VERIFY_EMAIL = "verify_email"
    RESET_PASSWORD = "reset_password"


class InvalidTokenError(UnauthorizedError):
    code, message = "invalid_token", "Token is invalid or expired"


class JWTService:
    """Creates and checks tokens. Knows nothing about users or the database."""

    lifetimes = {
        TokenType.ACCESS: timedelta(minutes=settings.JWT_ACCESS_MINUTES),
        TokenType.REFRESH: timedelta(days=settings.JWT_REFRESH_DAYS),
        TokenType.VERIFY_EMAIL: timedelta(days=1),
        TokenType.RESET_PASSWORD: timedelta(hours=1),
    }

    def create(self, type: TokenType, user_id: int, version: int) -> str:
        """`version` is the user's token_version: raising it revokes older tokens."""
        now = utcnow()
        payload = {
            "sub": str(user_id),
            "type": type,
            "ver": version,
            "jti": uuid4().hex,
            "iat": now,
            "exp": now + self.lifetimes[type],
        }
        return jwt.encode(payload, settings.JWT_SECRET, ALGORITHM)

    def decode(self, token: str, type: TokenType) -> dict[str, Any]:
        try:
            payload = jwt.decode(token, settings.JWT_SECRET, [ALGORITHM])
        except jwt.PyJWTError as exc:
            raise InvalidTokenError from exc
        if payload.get("type") != type:
            raise InvalidTokenError
        return payload


jwt_service = JWTService()
