import asyncio
import logging
from typing import Any

from kombu.exceptions import OperationalError

from src.services.tasks import send_email

logger = logging.getLogger(__name__)


async def queue_email(to: str, subject: str, template: str, **context: Any) -> None:
    """Puts an email into the queue. `template` is a file in assets/email_templates.

    Call it after commit, otherwise the email may be sent for a rolled back change.
    """
    try:
        # Publishing is blocking network I/O, so it runs in a thread.
        await asyncio.to_thread(send_email.delay, to, subject, template, context)
    except OperationalError:
        logger.exception("Email '%s' was not queued", template)
