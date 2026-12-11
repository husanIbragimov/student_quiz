"""Connects the bot to a domain: python -m src.set_webhook https://example.com

Telegram sends updates to this domain, and the bot's menu button opens FRONTEND_URL.
"""

import asyncio
import sys

from src.core.config import settings
from src.core.exceptions import AppError
from src.integrations.http import http_client
from src.integrations.telegram.client import telegram_client


async def main(base_url: str) -> None:
    if not settings.TELEGRAM_WEBHOOK_SECRET:
        sys.exit("Set TELEGRAM_WEBHOOK_SECRET in .envs/.env first")
    if not settings.FRONTEND_URL.startswith("https://"):
        sys.exit("FRONTEND_URL must be the https address of the Mini App")
    url = f"{base_url.rstrip('/')}/api/v1/telegram/webhook"
    try:
        await telegram_client.call(
            "setWebhook",
            url=url,
            secret_token=settings.TELEGRAM_WEBHOOK_SECRET,
            allowed_updates=["message"],
        )
        button = {"type": "web_app", "text": "Quiz", "web_app": {"url": settings.FRONTEND_URL}}
        await telegram_client.call("setChatMenuButton", menu_button=button)
    except AppError as exc:
        # No traceback: it would print the bot token inside the URL.
        sys.exit(f"Failed: {exc.message}")
    finally:
        await http_client.aclose()
    print(f"Webhook: {url}\nMenu button: {settings.FRONTEND_URL}")


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].startswith("https://"):
        sys.exit("Usage: python -m src.set_webhook https://example.com")
    asyncio.run(main(sys.argv[1]))
