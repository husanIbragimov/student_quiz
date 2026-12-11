"""Tells Telegram where to send updates: python -m src.set_webhook https://example.com"""

import asyncio
import sys

from src.core.config import settings
from src.core.exceptions import AppError
from src.integrations.http import http_client
from src.integrations.telegram.client import telegram_client


async def main(base_url: str) -> None:
    if not settings.TELEGRAM_WEBHOOK_SECRET:
        sys.exit("Set TELEGRAM_WEBHOOK_SECRET in .envs/.env first")
    url = f"{base_url.rstrip('/')}/api/v1/telegram/webhook"
    try:
        await telegram_client.call(
            "setWebhook",
            url=url,
            secret_token=settings.TELEGRAM_WEBHOOK_SECRET,
            allowed_updates=["message"],
        )
    except AppError as exc:
        # No traceback: it would print the bot token inside the URL.
        sys.exit(f"Failed: {exc.message}")
    finally:
        await http_client.aclose()
    print(f"Webhook is set: {url}")


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].startswith("https://"):
        sys.exit("Usage: python -m src.set_webhook https://example.com")
    asyncio.run(main(sys.argv[1]))
