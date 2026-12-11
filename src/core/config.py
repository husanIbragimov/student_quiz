from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """All settings, read from environment variables or .envs/.env."""

    model_config = SettingsConfigDict(env_file=BASE_DIR / ".envs" / ".env", extra="ignore")

    # App
    APP_NAME: str = "Student Quiz"
    ENVIRONMENT: Literal["local", "test", "production"] = "local"
    CORS_ORIGINS: list[str] = []
    FRONTEND_URL: str = "http://localhost:3000"

    # Files
    MEDIA_DIR: Path = BASE_DIR / "media"
    PRIVATE_DIR: Path = BASE_DIR / "private"  # files that are never served
    ASSETS_DIR: Path = BASE_DIR / "assets"
    MAX_IMAGE_MB: int = 5
    MAX_FILE_MB: int = 20  # keep below client_max_body_size in docker/nginx/nginx.conf

    # Quiz: the percent each grade starts from, everything below is 2
    GRADE_LIMITS: dict[int, int] = {5: 86, 4: 71, 3: 56}

    # AI (Claude): see .envs/.env.example
    ANTHROPIC_API_KEY: str = ""
    AI_MODEL: str = "claude-haiku-5-5"
    AI_EFFORT: Literal["", "low", "medium", "high", "xhigh", "max"] = "medium"
    AI_MAX_TOKENS: int = 64_000  # of one answer, thinking included
    AI_REFUSAL_FALLBACK: bool = False
    # Dollars per million tokens. Change them together with AI_MODEL.
    AI_INPUT_PRICE: Decimal = Decimal("0.10")
    AI_OUTPUT_PRICE: Decimal = Decimal("0.50")
    AI_LONG_PROMPT_TOKENS: int = 100_000
    AI_LONG_PRICE_FACTOR: int = 5
    AI_DAILY_LIMIT: int = 5  # generations per user
    AI_DAILY_BUDGET_USD: Decimal = Decimal(20)  # of all users together
    # How long a document may be
    AI_MAX_PDF_PAGES: int = 100
    AI_MAX_CHARS: int = 200_000

    # PostgreSQL
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "app"
    POSTGRES_PASSWORD: str = "app"
    POSTGRES_DB: str = "app"
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 5
    DB_POOL_TIMEOUT: int = 10
    DB_STATEMENT_TIMEOUT_MS: int = 15_000
    DB_SLOW_QUERY_MS: int = 300

    # Redis and RabbitMQ
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "amqp://app:app@localhost:5672//"

    # JWT
    JWT_SECRET: str
    JWT_ACCESS_MINUTES: int = 15
    JWT_REFRESH_DAYS: int = 30

    # SMTP
    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 1025
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_TLS: Literal["none", "starttls", "ssl"] = "none"
    EMAIL_FROM: str = "no-reply@example.com"

    # Google
    GOOGLE_CLIENT_ID: str = ""

    # Telegram
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_BOT_USERNAME: str = ""  # without @
    TELEGRAM_WEBHOOK_SECRET: str = ""  # empty: the webhook rejects everything

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"

    @property
    def database_url(self) -> URL:
        # psycopg 3 serves both the async API and the sync Celery workers.
        return URL.create(
            "postgresql+psycopg",
            username=self.POSTGRES_USER,
            password=self.POSTGRES_PASSWORD,
            host=self.POSTGRES_HOST,
            port=self.POSTGRES_PORT,
            database=self.POSTGRES_DB,
        )

    @model_validator(mode="after")
    def check_jwt_secret(self) -> "Settings":
        if len(self.JWT_SECRET) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters")
        if self.is_production and self.JWT_SECRET.startswith("change-me"):
            raise ValueError("JWT_SECRET must be changed in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
