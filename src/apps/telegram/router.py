import hmac
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header

from src.apps.telegram.schemas import Update
from src.apps.telegram.service import TelegramService
from src.core.config import settings
from src.core.exceptions import ForbiddenError

router = APIRouter(prefix="/telegram", tags=["telegram"])

ServiceDep = Annotated[TelegramService, Depends()]


async def check_secret(
    secret: Annotated[str, Header(alias="X-Telegram-Bot-Api-Secret-Token")] = "",
) -> None:
    """Telegram sends back the secret given to setWebhook: proves the request is Telegram's."""
    expected = settings.TELEGRAM_WEBHOOK_SECRET
    if not expected or not hmac.compare_digest(secret.encode(), expected.encode()):
        raise ForbiddenError


@router.post("/webhook", dependencies=[Depends(check_secret)])
async def webhook(update: Update, service: ServiceDep) -> dict[str, Any]:
    return service.handle(update)
