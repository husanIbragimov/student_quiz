import asyncio
import time
from datetime import timedelta

import pytest
from sqlalchemy import func, select, update

from src.apps.auth.referral import StartParam, parse_start_param
from src.apps.auth.tasks import delete_unverified_users
from src.common.utils import utcnow
from src.core.config import settings
from src.core.database import session_factory
from src.models import User
from tests.conftest import auth_header, sign_init_data


@pytest.fixture
def sign_in(client):
    async def send(**kwargs):
        return await client.post("/auth/telegram", json={"init_data": sign_init_data(**kwargs)})

    return send


@pytest.fixture
def get_me(client):
    async def get(response):
        headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
        return (await client.get("/users/me", headers=headers)).json()

    return get


async def count_users() -> int:
    async with session_factory() as session:
        return await session.scalar(select(func.count()).select_from(User))


@pytest.mark.parametrize(
    ("code", "language"), [("ru-RU", "ru"), ("en", "en"), ("fr", "uz"), (None, "uz")]
)
async def test_new_user_signs_in(sign_in, get_me, code, language):
    response = await sign_in(
        user={"last_name": "Valiyev", "username": "ali", "language_code": code}
    )
    assert response.status_code == 200
    me = await get_me(response)
    assert me["full_name"] == "Ali Valiyev"
    assert (me["username"], me["language"], me["theme"]) == ("ali", language, "system")
    assert (me["email"], me["is_verified"]) == (None, True)
    assert me["referral_link"].startswith("https://t.me/quiz_test_bot?startapp=r_")


async def test_second_login_same_user(sign_in, get_me):
    await sign_in(user={"language_code": "ru"})
    me = await get_me(await sign_in(user={"first_name": "Vali", "language_code": "en"}))
    assert await count_users() == 1
    assert (me["full_name"], me["language"]) == ("Vali", "ru")


@pytest.mark.parametrize(
    "init_data",
    [
        sign_init_data(token="999:other-bot"),
        sign_init_data().replace("77", "78"),
        sign_init_data().rsplit("&hash=", 1)[0],
        sign_init_data(auth_date=int(time.time()) - 3601),
        "",
        "hash=ab%FF",
        "user=1&user=2",
        "x" * 10_000,
    ],
)
async def test_bad_init_data(client, init_data):
    response = await client.post("/auth/telegram", json={"init_data": init_data})
    assert (response.status_code, response.json()["code"]) == (401, "invalid_init_data")


async def test_login_is_closed_without_bot_token(client, monkeypatch):
    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", "")
    response = await client.post("/auth/telegram", json={"init_data": sign_init_data(token="")})
    assert response.status_code == 401


async def test_concurrent_first_login(sign_in):
    responses = await asyncio.gather(*(sign_in() for _ in range(4)))
    assert [r.status_code for r in responses] == [200] * 4
    assert await count_users() == 1


async def test_many_users_behind_one_ip_can_sign_in(sign_in):
    for telegram_id in range(1, 16):
        assert (await sign_in(user={"id": telegram_id})).status_code == 200


async def test_big_telegram_id(sign_in):
    assert (await sign_in(user={"id": 7_000_000_000})).status_code == 200


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("r_Abcd1234", StartParam(None, "Abcd1234")),
        ("t_Abcdefgh12", StartParam("Abcdefgh12", None)),
        ("t_Abcdefgh12_Abcd1234", StartParam("Abcdefgh12", "Abcd1234")),
        ("r_short", StartParam(None, None)),
        ("r_Abcd1234\n", StartParam(None, None)),
        ("", StartParam(None, None)),
        (None, StartParam(None, None)),
    ],
)
def test_parse_start_param(value, expected):
    assert parse_start_param(value) == expected


@pytest.mark.parametrize("start_param", ["r_{code}", "t_Abcdefgh12_{code}"])
async def test_referral(client, sign_in, make_user, start_param):
    inviter = await make_user()
    start_param = start_param.format(code=inviter.referral_code)
    await sign_in(start_param=start_param)
    await sign_in(start_param=start_param)  # an existing user is not counted again
    me = (await client.get("/users/me", headers=auth_header(inviter))).json()
    assert me["referral_count"] == 1


async def test_existing_user_is_not_a_referral(client, sign_in, make_user):
    await sign_in()
    inviter = await make_user()
    await sign_in(start_param=f"r_{inviter.referral_code}")
    me = (await client.get("/users/me", headers=auth_header(inviter))).json()
    assert me["referral_count"] == 0


async def test_unknown_referral_code_is_ignored(sign_in):
    assert (await sign_in(start_param="r_Nobody12")).status_code == 200


async def test_telegram_user_survives_cleanup(sign_in):
    await sign_in()
    async with session_factory() as session:
        await session.execute(update(User).values(created_at=utcnow() - timedelta(days=8)))
        await session.commit()
    delete_unverified_users()
    assert await count_users() == 1


async def test_update_language_and_theme(client, user):
    headers = auth_header(user)
    body = {"language": "en", "theme": "dark"}
    response = await client.patch("/users/me", json=body, headers=headers)
    assert response.status_code == 200
    me = (await client.get("/users/me", headers=headers)).json()
    assert (me["language"], me["theme"]) == ("en", "dark")


@pytest.mark.parametrize("body", [{"language": "xx"}, {"theme": "pink"}, {"language": None}])
async def test_unknown_language_or_theme(client, user, body):
    response = await client.patch("/users/me", json=body, headers=auth_header(user))
    assert response.status_code == 422


async def test_rate_limit_counts_each_user(client, make_user):
    first, second = await make_user(), await make_user(email="b@example.com")

    async def upload(user):
        files = {"file": ("a.txt", b"x")}
        data = {"folder": "images"}
        headers = auth_header(user)
        return await client.post("/file/upload", files=files, data=data, headers=headers)

    for _ in range(30):
        await upload(first)
    assert (await upload(first)).status_code == 429
    assert (await upload(second)).status_code == 422
