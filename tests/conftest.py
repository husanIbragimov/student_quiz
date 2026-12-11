import hashlib
import hmac
import json
import os
import time
from urllib.parse import urlencode

# Must run before src is imported: tests use their own database and Redis db.
os.environ["ENVIRONMENT"] = "test"
os.environ["POSTGRES_DB"] = "app_test"
os.environ["REDIS_URL"] = os.getenv("TEST_REDIS_URL", "redis://redis:6379/15")
os.environ["TELEGRAM_BOT_TOKEN"] = "123456:test-bot-token"
os.environ["TELEGRAM_BOT_USERNAME"] = "quiz_test_bot"
os.environ["ANTHROPIC_API_KEY"] = "test-key"  # never the real one
os.environ.setdefault("JWT_SECRET", "test-secret-test-secret-test-secret")

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, text

from src.apps.auth.models import User
from src.core.config import BASE_DIR, settings
from src.core.database import engine, session_factory
from src.core.redis import redis_client
from src.main import app
from src.models import Base
from src.services.jwt import TokenType, jwt_service
from src.services.password import hash_password


@pytest.fixture(scope="session", autouse=True)
def database():
    """Creates the test database once and brings it to the latest migration."""
    url = settings.database_url
    admin_url = url.set(drivername="postgresql", database="postgres")
    with psycopg.connect(
        admin_url.render_as_string(hide_password=False), autocommit=True
    ) as connection:
        query = "SELECT 1 FROM pg_database WHERE datname = 'app_test'"
        if connection.execute(query).fetchone() is None:
            connection.execute("CREATE DATABASE app_test")
    command.upgrade(Config(BASE_DIR / "alembic.ini"), "head")


@pytest.fixture(autouse=True)
async def clean(database, tmp_path, monkeypatch):
    """Every test starts with empty tables, an empty Redis and its own media folder."""
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    async with engine.begin() as connection:
        await connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    await redis_client.flushdb()
    monkeypatch.setattr(settings, "MEDIA_DIR", tmp_path)


@pytest.fixture(autouse=True)
def emails(monkeypatch):
    """Emails are collected here instead of going to Celery."""
    sent = []
    monkeypatch.setattr("src.services.email.send_email.delay", lambda *args: sent.append(args))
    return sent


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app), base_url="http://test/api/v1") as client:
        yield client


@pytest.fixture
def make_user():
    async def make(**values) -> User:
        defaults = {"email": "user@example.com", "full_name": "User", "is_verified": True}
        password = await hash_password("password123")
        async with session_factory() as session:
            user = User(**(defaults | {"hashed_password": password} | values))
            session.add(user)
            await session.commit()
        return user

    return make


def auth_header(user: User) -> dict[str, str]:
    token = jwt_service.create(TokenType.ACCESS, user.id, user.token_version)
    return {"Authorization": f"Bearer {token}"}


def sign_init_data(
    user: dict | None = None,
    start_param: str | None = None,
    auth_date: int | None = None,
    token: str = "123456:test-bot-token",
) -> str:
    """Builds initData the way Telegram does."""
    fields = {
        "auth_date": str(auth_date or int(time.time())),
        "query_id": "AAE",
        "signature": "ed25519-signature",
        "user": json.dumps({"id": 77, "first_name": "Ali"} | (user or {})),
    }
    if start_param:
        fields["start_param"] = start_param
    lines = "\n".join(f"{key}={fields[key]}" for key in sorted(fields))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    digest = hmac.new(secret, lines.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields | {"hash": digest})


@pytest.fixture
async def user(make_user):
    return await make_user()


@pytest.fixture
async def admin(make_user):
    return await make_user(email="admin@example.com", is_superuser=True)


@pytest.fixture
def queries():
    """Collects executed SQL: catches N+1 queries."""
    statements = []

    def collect(conn, cursor, statement, *args):
        statements.append(statement)

    event.listen(engine.sync_engine, "before_cursor_execute", collect)
    yield statements
    event.remove(engine.sync_engine, "before_cursor_execute", collect)


def question(**changes) -> dict:
    options = [{"text": "3"}, {"text": "4", "is_correct": True}]
    return {"text": "$2+2$ = ?", "options": options} | changes


@pytest.fixture
def api(client, user):
    """Calls the API as the author and returns the response."""

    async def call(method: str, path: str, body: dict | None = None, as_user: User = user):
        return await client.request(method, path, json=body, headers=auth_header(as_user))

    return call


@pytest.fixture
def make_quiz(api):
    async def make(questions=(), **values) -> dict:
        quiz = (await api("POST", "/quizzes", {"title": "Matematika"} | values)).json()
        for item in questions:
            response = await api("POST", f"/quizzes/{quiz['id']}/questions", item)
            assert response.status_code == 201, response.json()
        return quiz

    return make


@pytest.fixture
async def stranger(make_user):
    return await make_user(email="stranger@example.com")
