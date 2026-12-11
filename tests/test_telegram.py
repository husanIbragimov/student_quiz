import pytest

from src.core.config import settings

SECRET = "webhook-secret"
HEADERS = {"X-Telegram-Bot-Api-Secret-Token": SECRET}


@pytest.fixture(autouse=True)
def bot_settings(monkeypatch):
    monkeypatch.setattr(settings, "TELEGRAM_WEBHOOK_SECRET", SECRET)
    monkeypatch.setattr(settings, "FRONTEND_URL", "https://quiz.example.com")


def message(text: str, language: str | None = "uz") -> dict:
    return {
        "update_id": 1,
        "message": {
            "message_id": 1,
            "chat": {"id": 77, "type": "private"},
            "from": {"id": 77, "is_bot": False, "first_name": "Ali", "language_code": language},
            "text": text,
        },
    }


@pytest.mark.parametrize("text", ["/start", "/start r_abc", "/start@quiz_bot"])
async def test_start_opens_mini_app(client, text):
    response = await client.post("/telegram/webhook", json=message(text), headers=HEADERS)
    assert response.status_code == 200
    body = response.json()
    assert (body["method"], body["chat_id"]) == ("sendMessage", 77)
    button = body["reply_markup"]["inline_keyboard"][0][0]
    assert button["web_app"]["url"] == "https://quiz.example.com"


@pytest.mark.parametrize(
    ("language", "button"),
    [
        ("uz", "Ilovani ochish"),
        ("ru", "Открыть приложение"),
        ("en-US", "Open app"),
        ("fr", "Ilovani ochish"),
        (None, "Ilovani ochish"),
    ],
)
async def test_start_speaks_user_language(client, language, button):
    response = await client.post(
        "/telegram/webhook", json=message("/start", language), headers=HEADERS
    )
    assert response.json()["reply_markup"]["inline_keyboard"][0][0]["text"] == button


@pytest.mark.parametrize(
    "update",
    [
        message("salom"),
        message("/started"),
        {"update_id": 2},
        {"update_id": 3, "message": {"chat": {"id": -5, "type": "group"}, "photo": []}},
        message("/start") | {"message": {"chat": {"id": -5, "type": "group"}, "text": "/start"}},
    ],
)
async def test_other_updates_are_ignored(client, update):
    response = await client.post("/telegram/webhook", json=update, headers=HEADERS)
    assert (response.status_code, response.json()) == (200, {})


@pytest.mark.parametrize("headers", [{}, {"X-Telegram-Bot-Api-Secret-Token": "wrong"}])
async def test_wrong_secret_is_rejected(client, headers):
    response = await client.post("/telegram/webhook", json=message("/start"), headers=headers)
    assert response.status_code == 403


async def test_webhook_is_closed_without_configured_secret(client, monkeypatch):
    monkeypatch.setattr(settings, "TELEGRAM_WEBHOOK_SECRET", "")
    headers = {"X-Telegram-Bot-Api-Secret-Token": ""}
    response = await client.post("/telegram/webhook", json=message("/start"), headers=headers)
    assert response.status_code == 403
