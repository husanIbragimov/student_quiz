import logging
from datetime import timedelta

from sqlalchemy import delete

from src.apps.auth.models import User
from src.common.utils import utcnow
from src.core.celery import celery_app
from src.core.database import worker_session

logger = logging.getLogger(__name__)


@celery_app.task
def delete_unverified_users(days: int = 7) -> None:
    """Runs daily (see beat_schedule): removes accounts whose email was never confirmed."""
    query = delete(User).where(
        User.is_verified.is_(False), User.created_at < utcnow() - timedelta(days=days)
    )
    with worker_session() as session:
        deleted = session.execute(query).rowcount
    logger.info("Deleted %s unverified users", deleted)
