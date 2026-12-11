import asyncio

import pytest
from sqlalchemy import func, select, update

from src.core.database import session_factory
from src.models import Attempt, Question, Quiz
from tests.conftest import question


@pytest.fixture
async def quiz(api, make_quiz):
    """Two questions: the first has one right answer, the second has two."""
    two_right = question(
        text="Juft sonlar",
        options=[
            {"text": "2", "is_correct": True},
            {"text": "3"},
            {"text": "4", "is_correct": True},
        ],
    )
    quiz = await make_quiz([question(), two_right])
    await api("POST", f"/quizzes/{quiz['id']}/publish")
    return quiz


@pytest.fixture
def start(api, quiz, stranger):
    async def call(as_user=stranger):
        response = await api("POST", f"/quizzes/by-code/{quiz['code']}/attempts", as_user=as_user)
        assert response.status_code == 200, response.json()
        return response.json()

    return call


@pytest.fixture
def answer(api, stranger):
    """Answers a question by the texts of its options."""

    async def call(attempt: dict, index: int, *texts: str):
        item = attempt["questions"][index]
        ids = [o["id"] for o in item["options"] if o["text"] in texts]
        path = f"/attempts/{attempt['id']}/answers/{item['id']}"
        return await api("PUT", path, {"option_ids": ids}, stranger)

    return call


@pytest.fixture
def finish(api, stranger):
    async def call(attempt: dict):
        return await api("POST", f"/attempts/{attempt['id']}/finish", as_user=stranger)

    return call


async def test_solve(api, stranger, quiz, start, answer, finish):
    attempt = await start()
    assert attempt["quiz_title"] == "Matematika"
    assert [q["multiple"] for q in attempt["questions"]] == [False, True]
    assert (await answer(attempt, 0, "4")).status_code == 204
    assert (await answer(attempt, 1, "2")).status_code == 204

    result = (await finish(attempt)).json()
    assert result["status"] == "finished"
    assert (result["correct_count"], result["total"]) == (1, 2)
    assert (result["percent"], result["grade"]) == (50, 2)
    assert [o["is_correct"] for o in result["questions"][0]["options"]] == [False, True]
    assert result["quiz"]["can_rate"] is True

    history = (await api("GET", "/attempts", as_user=stranger)).json()
    assert [(a["id"], a["quiz_title"], a["percent"]) for a in history["items"]] == [
        (attempt["id"], "Matematika", 50)
    ]
    assert (await api("GET", f"/attempts/{attempt['id']}", as_user=stranger)).json() == result


async def test_answers_do_not_leak(api, stranger, start, answer):
    attempt = await start()
    await answer(attempt, 0, "3")
    for path in (f"/attempts/{attempt['id']}", "/attempts"):
        text = (await api("GET", path, as_user=stranger)).text
        assert "is_correct" not in text
        assert "snapshot" not in text


async def test_double_start(start):
    attempts = await asyncio.gather(*(start() for _ in range(4)))
    assert len({attempt["id"] for attempt in attempts}) == 1


async def test_double_finish(start, answer, finish):
    attempt = await start()
    await answer(attempt, 0, "4")
    first, second = await asyncio.gather(finish(attempt), finish(attempt))
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()


async def test_concurrent_answers_are_all_kept(start, answer, finish):
    attempt = await start()
    await asyncio.gather(answer(attempt, 0, "4"), answer(attempt, 1, "2", "4"))
    assert (await finish(attempt)).json()["percent"] == 100


async def test_resume_and_retry(start, answer, finish):
    attempt = await start()
    await answer(attempt, 0, "4")
    resumed = await start()
    assert resumed["id"] == attempt["id"]
    assert list(resumed["answers"]) == [str(attempt["questions"][0]["id"])]

    await finish(attempt)
    retry = await start()
    assert retry["id"] != attempt["id"]
    assert retry["answers"] == {}


async def test_answer_can_be_cleared(start, answer, finish):
    attempt = await start()
    await answer(attempt, 0, "4")
    assert (await answer(attempt, 0)).status_code == 204
    assert (await finish(attempt)).json()["correct_count"] == 0


async def test_snapshot(api, quiz, start, answer, finish):
    attempt = await start()
    question_id = attempt["questions"][0]["id"]
    wrong = question(options=[{"text": "3", "is_correct": True}, {"text": "4"}])
    await api("PUT", f"/questions/{question_id}", wrong)
    await api("DELETE", f"/quizzes/{quiz['id']}")

    assert (await answer(attempt, 0, "4")).status_code == 204
    result = (await finish(attempt)).json()
    assert result["correct_count"] == 1
    assert result["quiz"] is None


async def test_foreign_attempt(api, user, start):
    attempt = await start()  # by a stranger; the caller below is the quiz author
    question_id = attempt["questions"][0]["id"]
    path = f"/attempts/{attempt['id']}"
    for method, url, body in [
        ("GET", path, None),
        ("POST", f"{path}/finish", None),
        ("PUT", f"{path}/answers/{question_id}", {"option_ids": []}),
    ]:
        assert (await api(method, url, body)).status_code == 404
    assert (await api("GET", "/attempts")).json()["total"] == 0


async def test_bad_answer(api, stranger, start, answer, finish):
    attempt = await start()
    first, second = attempt["questions"]
    path = f"/attempts/{attempt['id']}/answers"

    async def status(question_id, ids):
        body = {"option_ids": ids}
        return (await api("PUT", f"{path}/{question_id}", body, stranger)).status_code

    assert await status(999, []) == 422
    assert await status(first["id"], [second["options"][0]["id"]]) == 422
    assert await status(first["id"], [o["id"] for o in first["options"]]) == 422  # one is right
    assert await status(second["id"], [second["options"][0]["id"]] * 2) == 422

    await finish(attempt)
    assert (await answer(attempt, 0, "4")).status_code == 409


async def test_unavailable_quiz(api, quiz, stranger):
    await api("DELETE", f"/quizzes/{quiz['id']}")
    path = f"/quizzes/by-code/{quiz['code']}/attempts"
    assert (await api("POST", path, as_user=stranger)).status_code == 404


async def test_rating(api, user, stranger, make_user, quiz, start, finish):
    path = f"/quizzes/{quiz['id']}/rating"
    attempt = await start()
    assert (await api("PUT", path, {"value": 5}, stranger)).status_code == 403  # not finished
    await finish(attempt)
    for value in (0, 6):
        assert (await api("PUT", path, {"value": value}, stranger)).status_code == 422

    responses = await asyncio.gather(*(api("PUT", path, {"value": 2}, stranger) for _ in range(3)))
    assert [r.status_code for r in responses] == [200] * 3
    response = await api("PUT", path, {"value": 4}, stranger)
    assert response.json() == {"rating_avg": 4.0, "rating_count": 1}
    result = (await api("GET", f"/attempts/{attempt['id']}", as_user=stranger)).json()
    assert result["quiz"]["my_rating"] == 4

    other = await make_user(email="other@example.com")
    mine = await start(other)
    await api("POST", f"/attempts/{mine['id']}/finish", as_user=other)
    assert (await api("PUT", path, {"value": 1}, other)).json() == {
        "rating_avg": 2.5,
        "rating_count": 2,
    }


async def test_author_cannot_rate(api, user, quiz, start):
    attempt = await start(user)
    result = (await api("POST", f"/attempts/{attempt['id']}/finish")).json()
    assert result["quiz"]["can_rate"] is False
    path = f"/quizzes/{quiz['id']}/rating"
    assert (await api("PUT", path, {"value": 5})).status_code == 403


async def test_deleted_author_keeps_results(stranger, user, start, finish):
    await finish(await start())
    async with session_factory() as session:
        await session.delete(await session.merge(user))
        await session.commit()
        assert await session.scalar(select(func.count()).select_from(Attempt)) == 1
        assert await session.scalar(select(Quiz.author_id)) is None


async def test_ai_note_is_not_sent_to_solver(start):
    async with session_factory() as session:
        await session.execute(update(Question).values(ai_note="generated"))
        await session.commit()
    assert "ai_note" not in str(await start())
