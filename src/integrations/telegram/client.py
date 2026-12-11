from typing import Any

from src.core.config import settings
from src.core.exceptions import IntegrationError
from src.integrations.http import BaseClient


class TelegramClient(BaseClient):
    """Bot API. Usage: await telegram_client.call("sendMessage", chat_id=1, text="Salom")"""

    base_url = "https://api.telegram.org"

    async def call(self, method: str, **params: Any) -> Any:
        if not settings.TELEGRAM_BOT_TOKEN:
            raise IntegrationError("Telegram bot is not configured")
        path = f"/bot{settings.TELEGRAM_BOT_TOKEN}/{method}"
        return (await self.request("POST", path, json=params))["result"]


telegram_client = TelegramClient()
