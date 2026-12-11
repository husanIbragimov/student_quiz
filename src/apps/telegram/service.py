from typing import Any

from src.apps.telegram.schemas import Message, Update
from src.core.config import settings

DEFAULT_LANGUAGE = "uz"
# Language -> (greeting, button).
START_TEXTS = {
    "uz": ("Test tuzing, ulashing va yeching!", "Ilovani ochish"),
    "ru": ("Создавайте тесты, делитесь и решайте!", "Открыть приложение"),
    "en": ("Create quizzes, share them and solve!", "Open app"),
}


class TelegramService:
    def handle(self, update: Update) -> dict[str, Any]:
        """Returns the Bot API method Telegram runs as our reply; empty means no reply."""
        message = update.message
        if message is None or message.chat.type != "private" or not message.text:
            return {}
        command = message.text.split(maxsplit=1)[0].split("@")[0]
        return self._start(message) if command == "/start" else {}

    def _start(self, message: Message) -> dict[str, Any]:
        language = ((message.sender and message.sender.language_code) or "").split("-")[0]
        text, button = START_TEXTS.get(language, START_TEXTS[DEFAULT_LANGUAGE])
        web_app = {"text": button, "web_app": {"url": settings.FRONTEND_URL}}
        return {
            "method": "sendMessage",
            "chat_id": message.chat.id,
            "text": text,
            "reply_markup": {"inline_keyboard": [[web_app]]},
        }
