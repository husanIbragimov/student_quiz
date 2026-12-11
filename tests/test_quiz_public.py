import pytest
from sqlalchemy import update

from src.core.database import session_factory
from src.models import Category, Quiz
from tests.conftest import auth_header, question


@pytest.fixture
def make_public(api, make_quiz):
    async def make(**values) -> dict:
        quiz = await make_quiz([question()], **({"visibility": "public"} | values))
        await api("POST", f"/quizzes/{quiz['id']}/publish")
        return quiz

    return make


async def change(quiz: dict, **values) -> None:
    async with session_factory() as session:
        await session.execute(update(Quiz).where(Quiz.id == quiz["id"]).values(**values))
        await session.commit()


async def test_card(api, user, stranger, make_public):
    quiz = await make_public(description="Tavsif")
    await change(quiz, rating_sum=9, rating_count=2)
    response = await api("GET", f"/quizzes/by-code/{quiz['code']}", as_user=stranger)
    assert response.status_code == 200
    card = response.json()
    link = f"https://t.me/quiz_test_bot?startapp=t_{quiz['code']}_{stranger.referral_code}"
    assert card == {
        "id": quiz["id"],
        "code": quiz["code"],
        "title": "Matematika",
        "description": "Tavsif",
        "category": None,
        "question_count": 1,
        "rating_avg": 4.5,
        "rating_count": 2,
        "share_url": link,
        "author_name": user.full_name,
        "is_mine": False,
    }
    assert (await api("GET", f"/quizzes/by-code/{quiz['code']}")).json()["is_mine"] is True


async def test_link_quiz_is_not_listed(api, stranger, make_public):
    quiz = await make_public(visibility="link")
    assert (await api("GET", "/quizzes", as_user=stranger)).json()["total"] == 0
    response = await api("GET", f"/quizzes/by-code/{quiz['code']}", as_user=stranger)
    assert response.status_code == 200


@pytest.mark.parametrize(
    "values", [{"status": "draft"}, {"is_hidden": True}, {"deleted_at": "2026-01-01T00:00:00Z"}]
)
async def test_unavailable(api, stranger, make_public, values):
    quiz = await make_public()
    if "deleted_at" in values:
        await api("DELETE", f"/quizzes/{quiz['id']}")
    else:
        await change(quiz, **values)
    response = await api("GET", f"/quizzes/by-code/{quiz['code']}", as_user=stranger)
    assert (response.status_code, response.json()["code"]) == (404, "quiz_not_found")
    assert (await api("GET", "/quizzes", as_user=stranger)).json()["total"] == 0


async def test_search_and_category(api, make_public):
    async with session_factory() as session:
        category = Category(name="Fizika", slug="fizika")
        session.add(category)
        await session.commit()
    await make_public(title="Algebra")
    await make_public(title="Optika", category_id=category.id)

    async def titles(query):
        return [q["title"] for q in (await api("GET", f"/quizzes?{query}")).json()["items"]]

    assert await titles("") == ["Optika", "Algebra"]
    assert await titles("search=ALG") == ["Algebra"]
    assert await titles("search=%25") == []
    assert await titles(f"category_id={category.id}") == ["Optika"]


async def test_no_extra_queries(client, user, make_public, queries):
    async def count() -> int:
        queries.clear()
        await client.get("/quizzes", headers=auth_header(user))
        return len(queries)

    await make_public()
    one = await count()
    for _ in range(5):
        await make_public()
    assert await count() == one
