import asyncio

import pytest
from sqlalchemy import select, update

from src.apps.auth.models import User
from src.core.database import session_factory
from src.models import File, Question
from tests.conftest import question, sign_init_data


@pytest.fixture
def make_image():
    async def make(owner: User, path="images/a.png") -> int:
        async with session_factory() as session:
            file = File(path=path, original_name="a.png", size=1, uploaded_by_id=owner.id)
            session.add(file)
            await session.commit()
            return file.id

    return make


async def test_create_and_publish(api, user, make_quiz):
    quiz = await make_quiz([question()])
    assert (quiz["status"], quiz["visibility"]) == ("draft", "link")
    link = f"https://t.me/quiz_test_bot?startapp=t_{quiz['code']}_{user.referral_code}"
    assert quiz["share_url"] == link

    response = await api("POST", f"/quizzes/{quiz['id']}/publish")
    assert (response.status_code, response.json()["status"]) == (200, "published")

    detail = (await api("GET", f"/quizzes/{quiz['id']}")).json()
    assert detail["question_count"] == 1
    assert detail["questions"][0]["text"] == "$2+2$ = ?"
    assert [o["is_correct"] for o in detail["questions"][0]["options"]] == [False, True]
    assert detail["questions"][0]["problems"] == []

    page = (await api("GET", "/quizzes/my")).json()
    assert [(q["id"], q["question_count"]) for q in page["items"]] == [(quiz["id"], 1)]


@pytest.mark.parametrize(
    "bad",
    [
        question(text=" "),
        question(options=[{"text": "4", "is_correct": True}]),
        question(options=[{"text": "3"}, {"text": "4"}]),
        question(options=[{"text": " "}, {"text": "4", "is_correct": True}]),
    ],
)
async def test_publish_requirements(api, make_quiz, bad):
    quiz = await make_quiz([question(), bad])
    response = await api("POST", f"/quizzes/{quiz['id']}/publish")
    assert (response.status_code, response.json()["code"]) == (409, "quiz_not_ready")
    detail = (await api("GET", f"/quizzes/{quiz['id']}")).json()
    assert len(detail["questions"][1]["problems"]) == 1


async def test_quiz_without_questions_is_not_published(api, make_quiz):
    quiz = await make_quiz()
    assert (await api("POST", f"/quizzes/{quiz['id']}/publish")).status_code == 409


async def test_images_can_replace_text(api, user, make_quiz, make_image):
    image = await make_image(user)
    options = [{"image_id": image}, {"image_id": image, "is_correct": True}]
    quiz = await make_quiz([question(text="", image_id=image, options=options)])
    assert (await api("POST", f"/quizzes/{quiz['id']}/publish")).status_code == 200
    detail = (await api("GET", f"/quizzes/{quiz['id']}")).json()
    assert detail["questions"][0]["image"] == "/media/images/a.png"
    assert detail["questions"][0]["options"][0]["image"] == "/media/images/a.png"


async def test_published_stays_valid(api, make_quiz):
    quiz = await make_quiz([question()])
    await api("POST", f"/quizzes/{quiz['id']}/publish")
    saved = (await api("GET", f"/quizzes/{quiz['id']}")).json()["questions"][0]
    bad = question(options=[{"text": "1"}, {"text": "2"}])

    assert (await api("DELETE", f"/questions/{saved['id']}")).status_code == 409
    assert (await api("PUT", f"/questions/{saved['id']}", bad)).status_code == 409
    assert (await api("POST", f"/quizzes/{quiz['id']}/questions", bad)).status_code == 409
    assert (await api("GET", f"/quizzes/{quiz['id']}")).json()["questions"] == [saved]


async def test_question_is_replaced(api, make_quiz):
    quiz = await make_quiz([question(), question()])
    saved = (await api("GET", f"/quizzes/{quiz['id']}")).json()["questions"]
    new = question(text="Yangi", options=[{"text": t, "is_correct": True} for t in "abc"])
    response = await api("PUT", f"/questions/{saved[0]['id']}", new)
    assert response.status_code == 200
    assert (await api("DELETE", f"/questions/{saved[1]['id']}")).status_code == 204
    left = (await api("GET", f"/quizzes/{quiz['id']}")).json()["questions"]
    assert [q["text"] for q in left] == ["Yangi"]
    assert [o["text"] for o in left[0]["options"]] == ["a", "b", "c"]


async def test_limits(api, make_quiz, monkeypatch):
    monkeypatch.setattr("src.apps.quiz.service.MAX_QUESTIONS", 2)
    quiz = await make_quiz([question()])
    path = f"/quizzes/{quiz['id']}/questions"
    responses = await asyncio.gather(*(api("POST", path, question()) for _ in range(3)))
    assert sorted(r.status_code for r in responses) == [201, 409, 409]

    many = question(options=[{"text": "a"}] * 11)
    assert (await api("POST", path, many)).status_code == 422


@pytest.mark.parametrize(
    "text",
    [
        "$\\href{javascript:1}{x}$",
        "$\\csname class\\endcsname{a}{x}$",
        "$\\htmlData{a=1}{x}$",
        "a\x00b",
        "a" * 5001,
    ],
)
async def test_bad_text(api, make_quiz, text):
    quiz = await make_quiz()
    path = f"/quizzes/{quiz['id']}/questions"
    assert (await api("POST", path, question(text=text))).status_code == 422
    assert (await api("POST", path, question(options=[{"text": text}]))).status_code == 422


@pytest.mark.parametrize("title", ["", "  ", "a" * 201, "a\x00"])
async def test_bad_title(api, title):
    assert (await api("POST", "/quizzes", {"title": title})).status_code == 422


async def test_only_author(api, make_quiz, stranger):
    quiz = await make_quiz([question()])
    question_id = (await api("GET", f"/quizzes/{quiz['id']}")).json()["questions"][0]["id"]
    for method, path, body in [
        ("GET", f"/quizzes/{quiz['id']}", None),
        ("PATCH", f"/quizzes/{quiz['id']}", {"title": "x"}),
        ("DELETE", f"/quizzes/{quiz['id']}", None),
        ("POST", f"/quizzes/{quiz['id']}/publish", None),
        ("POST", f"/quizzes/{quiz['id']}/questions", question()),
        ("PUT", f"/quizzes/{quiz['id']}/questions/order", {"ids": [question_id]}),
        ("PUT", f"/questions/{question_id}", question()),
        ("DELETE", f"/questions/{question_id}", None),
    ]:
        assert (await api(method, path, body, stranger)).status_code == 404, (method, path)
    assert (await api("GET", "/quizzes/my", as_user=stranger)).json()["total"] == 0


async def test_foreign_image(api, make_quiz, stranger, make_image):
    image = await make_image(stranger)
    quiz = await make_quiz()
    path = f"/quizzes/{quiz['id']}/questions"
    assert (await api("POST", path, question(image_id=image))).status_code == 404
    options = [{"image_id": image}]
    assert (await api("POST", path, question(options=options))).status_code == 404


async def test_document_is_not_an_image(api, user, make_quiz, make_image):
    document = await make_image(user, "documents/a.pdf")
    quiz = await make_quiz()
    body = question(image_id=document)
    assert (await api("POST", f"/quizzes/{quiz['id']}/questions", body)).status_code == 404


async def test_reorder(api, make_quiz):
    quiz = await make_quiz([question(text=t) for t in "abc"])
    path = f"/quizzes/{quiz['id']}/questions/order"
    ids = [q["id"] for q in (await api("GET", f"/quizzes/{quiz['id']}")).json()["questions"]]
    assert (await api("PUT", path, {"ids": ids[::-1]})).status_code == 204
    detail = (await api("GET", f"/quizzes/{quiz['id']}")).json()
    assert [q["text"] for q in detail["questions"]] == ["c", "b", "a"]
    for wrong in (ids[:2], [*ids, 999], [ids[0]] * 3):
        assert (await api("PUT", path, {"ids": wrong})).status_code == 422


async def test_update_and_delete(api, make_quiz):
    quiz = await make_quiz()
    body = {"title": "Yangi", "visibility": "public"}
    response = await api("PATCH", f"/quizzes/{quiz['id']}", body)
    assert (response.json()["title"], response.json()["visibility"]) == ("Yangi", "public")
    assert (await api("DELETE", f"/quizzes/{quiz['id']}")).status_code == 204
    assert (await api("GET", f"/quizzes/{quiz['id']}")).status_code == 404
    assert (await api("GET", "/quizzes/my")).json()["total"] == 0


async def test_referral_falls_back_to_author(client, user, make_quiz):
    quiz = await make_quiz()
    init_data = sign_init_data(start_param=f"t_{quiz['code']}")
    await client.post("/auth/telegram", json={"init_data": init_data})
    async with session_factory() as session:
        query = select(User.referred_by_id).where(User.telegram_id == 77)
        assert await session.scalar(query) == user.id


async def test_login_is_required(client):
    for path in ("/quizzes", "/quizzes/my", "/quizzes/1", "/quizzes/by-code/x"):
        assert (await client.get(path)).status_code == 401


async def test_saving_a_question_clears_ai_note(api, make_quiz):
    quiz = await make_quiz([question()])
    async with session_factory() as session:
        await session.execute(update(Question).values(ai_note="generated"))
        await session.commit()
    [made] = (await api("GET", f"/quizzes/{quiz['id']}")).json()["questions"]
    assert made["ai_note"] == "generated"

    saved = (await api("PUT", f"/questions/{made['id']}", question())).json()
    assert saved["ai_note"] is None
