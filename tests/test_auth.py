import asyncio
import re
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from src.apps.auth.tasks import delete_unverified_users
from src.core.config import settings
from src.core.database import session_factory
from src.integrations.google.client import google_client
from src.integrations.google.schemas import GoogleKeys
from src.models import User
from tests.conftest import auth_header

CREDENTIALS = {"email": "user@example.com", "password": "password123"}


def token_from(email: tuple) -> str:
    return re.search(r"token=(.+)", email[3]["link"])[1]


async def test_register_verify_login(client, emails):
    body = {**CREDENTIALS, "email": "User@Example.com", "full_name": "Ali"}
    response = await client.post("/auth/register", json=body)
    assert response.status_code == 201
    assert response.json()["email"] == "user@example.com"

    response = await client.post("/auth/login", json=CREDENTIALS)
    assert (response.status_code, response.json()["code"]) == (403, "email_not_verified")

    response = await client.post("/auth/verify-email", json={"token": token_from(emails[0])})
    assert response.status_code == 204

    response = await client.post("/auth/login", json=CREDENTIALS)
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    me = await client.get("/users/me", headers=headers)
    assert me.json()["full_name"] == "Ali"


async def test_register_taken_email(client, user):
    response = await client.post("/auth/register", json={**CREDENTIALS, "full_name": "Ali"})
    assert (response.status_code, response.json()["code"]) == (409, "email_taken")


async def test_invalid_input_does_not_echo_password(client):
    response = await client.post("/auth/register", json={**CREDENTIALS, "password": "short"})
    assert response.status_code == 422
    assert "short" not in str(response.json().get("input", ""))
    assert {e["field"] for e in response.json()["errors"]} == {"password", "full_name"}


@pytest.mark.parametrize("email", ["user@example.com", "nobody@example.com"])
async def test_login_wrong_credentials(client, user, email):
    response = await client.post("/auth/login", json={"email": email, "password": "wrong"})
    assert (response.status_code, response.json()["code"]) == (401, "invalid_credentials")


async def test_login_is_rate_limited(client, user):
    bad = {**CREDENTIALS, "password": "wrong"}
    codes = [(await client.post("/auth/login", json=bad)).status_code for _ in range(11)]
    assert codes == [401] * 10 + [429]


async def test_refresh_token_works_once(client, user):
    tokens = (await client.post("/auth/login", json=CREDENTIALS)).json()
    body = {"refresh_token": tokens["refresh_token"]}
    responses = await asyncio.gather(*[client.post("/auth/refresh", json=body) for _ in range(5)])
    assert sorted(r.status_code for r in responses) == [200, 401, 401, 401, 401]


async def test_refresh_token_is_not_an_access_token(client, user):
    tokens = (await client.post("/auth/login", json=CREDENTIALS)).json()
    headers = {"Authorization": f"Bearer {tokens['refresh_token']}"}
    assert (await client.get("/users/me", headers=headers)).status_code == 401


async def test_logout(client, user):
    tokens = (await client.post("/auth/login", json=CREDENTIALS)).json()
    body = {"refresh_token": tokens["refresh_token"]}
    assert (await client.post("/auth/logout", json=body)).status_code == 204
    assert (await client.post("/auth/refresh", json=body)).status_code == 401


async def test_reset_password_signs_out_everywhere(client, user, emails):
    await client.post("/auth/forgot-password", json={"email": user.email})
    body = {"token": token_from(emails[0]), "new_password": "new-password"}
    assert (await client.post("/auth/reset-password", json=body)).status_code == 204
    assert (await client.get("/users/me", headers=auth_header(user))).status_code == 401
    # The link works once.
    assert (await client.post("/auth/reset-password", json=body)).status_code == 401
    login = {**CREDENTIALS, "password": "new-password"}
    assert (await client.post("/auth/login", json=login)).status_code == 200


async def test_forgot_password_hides_unknown_email(client, emails):
    response = await client.post("/auth/forgot-password", json={"email": "no@example.com"})
    assert response.status_code == 204
    assert emails == []


async def test_change_password(client, user):
    body = {"old_password": "password123", "new_password": "new-password"}
    headers = auth_header(user)
    tokens = (await client.post("/users/me/password", json=body, headers=headers)).json()
    assert (await client.get("/users/me", headers=headers)).status_code == 401
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    assert (await client.get("/users/me", headers=headers)).status_code == 200


# ---------- Google ----------
@pytest.fixture
def google_token(monkeypatch):
    """Signs tokens with our own key and makes the client trust it."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key(), as_dict=True) | {"kid": "k1"}

    async def load_keys():
        return GoogleKeys(keys=[jwk | {"alg": "RS256"}])

    monkeypatch.setattr(google_client, "_load_keys", load_keys)
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "our-app")

    def make(**claims) -> str:
        now = int(time.time())
        payload = {
            "iss": "https://accounts.google.com",
            "aud": "our-app",
            "sub": "google-1",
            "email": "user@example.com",
            "email_verified": True,
            "name": "Ali",
            "iat": now,
            "exp": now + 300,
        }
        return jwt.encode(payload | claims, key, "RS256", headers={"kid": "k1"})

    return make


async def test_google_creates_user_once(client, google_token):
    for _ in range(2):
        response = await client.post("/auth/google", json={"id_token": google_token()})
        assert response.status_code == 200
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    me = (await client.get("/users/me", headers=headers)).json()
    assert (me["id"], me["full_name"], me["is_verified"]) == (1, "Ali", True)


async def test_google_links_verified_user(client, user, google_token):
    assert (await client.post("/auth/google", json={"id_token": google_token()})).status_code == 200
    assert (await client.post("/auth/login", json=CREDENTIALS)).status_code == 200


async def test_google_drops_password_of_unverified_user(client, make_user, google_token):
    await make_user(is_verified=False)
    assert (await client.post("/auth/google", json={"id_token": google_token()})).status_code == 200
    assert (await client.post("/auth/login", json=CREDENTIALS)).status_code == 401


@pytest.mark.parametrize(
    "claims",
    [{"aud": "other-app"}, {"iss": "https://evil.com"}, {"exp": 1}, {"email_verified": False}],
)
async def test_google_rejects_bad_token(client, google_token, claims):
    response = await client.post("/auth/google", json={"id_token": google_token(**claims)})
    assert (response.status_code, response.json()["code"]) == (401, "invalid_google_token")


async def test_google_rejects_garbage(client, google_token):
    response = await client.post("/auth/google", json={"id_token": "garbage"})
    assert response.status_code == 401


# ---------- Users CRUD ----------
async def test_users_are_admin_only(client, user):
    assert (await client.get("/users")).status_code == 401
    assert (await client.get("/users", headers=auth_header(user))).status_code == 403


async def test_users_crud(client, admin):
    headers = auth_header(admin)
    body = {"email": "new@example.com", "password": "password123", "full_name": "New"}
    created = await client.post("/users", json=body, headers=headers)
    assert created.status_code == 201
    url = f"/users/{created.json()['id']}"

    listed = (await client.get("/users?search=NEW@", headers=headers)).json()
    assert (listed["total"], listed["items"][0]["email"]) == (1, "new@example.com")

    updated = await client.patch(url, json={"is_active": False}, headers=headers)
    assert updated.json()["is_active"] is False
    assert (await client.patch(url, json={"is_active": None}, headers=headers)).status_code == 422

    assert (await client.delete(url, headers=headers)).status_code == 204
    assert (await client.get(url, headers=headers)).status_code == 404


async def test_admin_cannot_lock_themselves_out(client, admin):
    headers, url = auth_header(admin), f"/users/{admin.id}"
    body = {"is_superuser": False}
    assert (await client.patch(url, json=body, headers=headers)).status_code == 403
    assert (await client.delete(url, headers=headers)).status_code == 403


async def test_inactive_user_is_rejected(client, make_user):
    user = await make_user(is_active=False)
    assert (await client.get("/users/me", headers=auth_header(user))).status_code == 403


async def test_delete_unverified_users_task(make_user, user):
    await make_user(email="old@example.com", is_verified=False)
    await asyncio.to_thread(delete_unverified_users, days=0)
    async with session_factory() as session:
        assert await session.get(User, user.id) is not None
        assert await session.get(User, user.id + 1) is None
