import asyncio
from datetime import timedelta
from decimal import Decimal

import pytest
from kombu.exceptions import OperationalError
from sqlalchemy import select

from src.apps.ai.repository import today_start
from src.core.config import settings
from src.core.database import session_factory
from src.models import Category, Generation, Question
from tests.conftest import auth_header, question

PDF = b"%PDF-1.7 salom"


@pytest.fixture(autouse=True)
def queue(monkeypatch):
    """Task ids are collected here instead of going to Celery."""
    sent = []
    monkeypatch.setattr("src.apps.ai.tasks.generate.delay", sent.append)
    return sent


@pytest.fixture(autouse=True)
def private(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "PRIVATE_DIR", tmp_path / "private")
    monkeypatch.setattr(settings, "MEDIA_DIR", tmp_path / "media")


@pytest.fixture
def send(client, user):
    async def call(file=None, as_user=user, **data):
        return await client.post(
            "/ai/generations",
            data=data,
            files={"file": file} if file else None,
            headers=auth_header(as_user),
        )

    return call


@pytest.fixture
def add(user):
    async def call(**values) -> Generation:
        defaults = {"user_id": user.id, "count": 20, "language": "uz", "status": "done"}
        async with session_factory() as session:
            generation = Generation(**(defaults | values))
            session.add(generation)
            await session.commit()
            return generation

    return call


async def rows() -> list[Generation]:
    async with session_factory() as session:
        return list(await session.scalars(select(Generation).order_by(Generation.id)))


def files(folder) -> list:
    return [path for path in folder.rglob("*") if path.is_file()]


def result(response) -> tuple[int, str]:
    return response.status_code, response.json()["code"]


async def test_create_from_prompt(send, queue, user):
    response = await send(prompt="  Amir Temur haqida  ")
    assert response.status_code == 202
    body = response.json()
    assert (body["status"], body["quiz_id"], body["error_code"]) == ("pending", None, None)
    [row] = await rows()
    assert queue == [row.id] == [body["id"]]
    assert (row.user_id, row.prompt, row.count, row.language) == (
        user.id,
        "Amir Temur haqida",
        20,
        "uz",
    )


async def test_login_is_required(client):
    assert (await client.post("/ai/generations", data={"prompt": "a"})).status_code == 401


@pytest.mark.parametrize("data", [{}, {"prompt": "   "}])
async def test_needs_source(send, data):
    assert result(await send(**data)) == (422, "nothing_to_generate")


@pytest.mark.parametrize(
    "data",
    [{"count": 0}, {"count": 51}, {"prompt": "a" * 2001}, {"prompt": "\x00"}, {"language": "de"}],
)
async def test_bounds(send, data):
    assert (await send(**({"prompt": "a"} | data))).status_code == 422
    assert await rows() == []


async def test_category(send):
    assert result(await send(category_id=99)) == (404, "category_not_found")
    async with session_factory() as session:
        session.add(Category(name="Tarix", slug="tarix"))
        await session.commit()
    assert (await send(category_id=1)).status_code == 202


@pytest.mark.parametrize("name", ["a.pdf", "a.docx", "a.xlsx", "a.pptx"])
async def test_file_is_private(send, name):
    content = PDF if name == "a.pdf" else b"PK\x03\x04"
    response = await send(file=(name, content))
    assert response.status_code == 202
    [row] = await rows()
    assert files(settings.PRIVATE_DIR) == [settings.PRIVATE_DIR / row.file_path]
    assert files(settings.MEDIA_DIR) == []
    assert response.json()["file_name"] == name
    assert row.file_path not in response.text


async def test_wrong_file(send):
    assert result(await send(file=("a.txt", b"salom"))) == (422, "invalid_file")
    assert result(await send(file=("a.pdf", b"salom"))) == (422, "invalid_file")
    assert await rows() == []


async def test_daily_limit(send, add):
    for _ in range(5):
        await add(created_at=today_start() - timedelta(seconds=1))
    for _ in range(4):
        await add()
    assert (await send(prompt="a")).status_code == 202


async def test_daily_limit_is_reached(send, add):
    for _ in range(5):
        await add()
    assert result(await send(file=("a.pdf", PDF))) == (429, "daily_limit")
    assert files(settings.PRIVATE_DIR) == []


async def test_failures_count_only_if_billed(send, add):
    for _ in range(5):
        await add(status="failed")
    for _ in range(4):
        await add(status="failed", input_tokens=10)
    assert (await send(prompt="a")).status_code == 202
    async with session_factory() as session:
        (await session.get(Generation, 10)).status = "done"
        await session.commit()
    assert result(await send(prompt="a")) == (429, "daily_limit")


async def test_admin_is_unlimited(send, add, admin, client):
    for _ in range(5):
        await add(user_id=admin.id)
    assert (await send(prompt="a", as_user=admin)).status_code == 202
    limits = await client.get("/ai/limits", headers=auth_header(admin))
    assert limits.json() == {"daily_limit": None, "left": None}


async def test_double_click(send):
    responses = await asyncio.gather(send(prompt="a"), send(prompt="a"))
    assert sorted(r.status_code for r in responses) == [202, 409]
    assert result(await send(prompt="a")) == (409, "generation_in_progress")
    assert len(await rows()) == 1


async def test_budget(send, add, stranger):
    await add(user_id=stranger.id, cost_usd=Decimal("25"), created_at=today_start() - timedelta(1))
    await add(user_id=stranger.id, cost_usd=Decimal("19.99"))
    assert (await send(prompt="a")).status_code == 202
    await add(user_id=stranger.id, cost_usd=Decimal("0.01"))
    assert result(await send(prompt="a", as_user=stranger)) == (503, "ai_unavailable")


async def test_no_key(send, monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "")
    assert result(await send(prompt="a")) == (503, "ai_unavailable")


async def test_broker_down(send, monkeypatch):
    def fail(generation_id):
        raise OperationalError

    monkeypatch.setattr("src.apps.ai.tasks.generate.delay", fail)
    assert result(await send(file=("a.pdf", PDF))) == (503, "ai_unavailable")
    [row] = await rows()
    assert (row.status, row.file_path) == ("failed", None)
    assert files(settings.PRIVATE_DIR) == []


async def test_existing_quiz(send, make_quiz, api, stranger):
    quiz = await make_quiz([question()])
    assert result(await send(prompt="a", quiz_id=quiz["id"], as_user=stranger)) == (
        404,
        "quiz_not_found",
    )
    assert (await send(prompt="a", quiz_id=quiz["id"])).status_code == 202
    assert (await rows())[0].quiz_id == quiz["id"]


async def test_published_quiz(send, make_quiz, api):
    quiz = await make_quiz([question()])
    await api("POST", f"/quizzes/{quiz['id']}/publish")
    assert result(await send(prompt="a", quiz_id=quiz["id"])) == (409, "quiz_published")


async def test_full_quiz(send, make_quiz):
    quiz = await make_quiz()
    async with session_factory() as session:
        session.add_all(Question(quiz_id=quiz["id"], position=i, text="a") for i in range(200))
        await session.commit()
    assert result(await send(prompt="a", quiz_id=quiz["id"])) == (409, "too_many_questions")


async def test_only_own_generations_are_seen(add, api, stranger):
    mine, other = await add(), await add(user_id=stranger.id)
    assert (await api("GET", f"/ai/generations/{mine.id}")).json()["status"] == "done"
    assert result(await api("GET", f"/ai/generations/{other.id}")) == (404, "generation_not_found")
    page = (await api("GET", "/ai/generations")).json()
    assert [item["id"] for item in page["items"]] == [mine.id]


async def test_limits(add, api):
    for _ in range(2):
        await add()
    assert (await api("GET", "/ai/limits")).json() == {"daily_limit": 5, "left": 3}
    for _ in range(4):
        await add()
    assert (await api("GET", "/ai/limits")).json()["left"] == 0
