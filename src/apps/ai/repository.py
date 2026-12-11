from collections.abc import Sequence
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, or_, select

from src.apps.ai.models import Generation, GenerationStatus
from src.apps.auth.models import User
from src.common.repository import BaseRepository
from src.common.schemas import PageParams
from src.common.utils import utcnow

TASHKENT = timezone(timedelta(hours=5))


def today_start() -> datetime:
    """Midnight in Tashkent."""
    now = utcnow().astimezone(TASHKENT)
    return now.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(UTC)


class GenerationRepository(BaseRepository[Generation]):
    model = Generation

    async def get_own(self, generation_id: int, user_id: int) -> Generation | None:
        return await self.get_by(id=generation_id, user_id=user_id)

    async def list_own(self, user_id: int, params: PageParams) -> tuple[Sequence[Generation], int]:
        query = select(Generation).where(Generation.user_id == user_id)
        return await self.paginate(query.order_by(Generation.id.desc()), params)

    async def lock_user(self, user_id: int) -> None:
        """Requests of one user go one by one, so the limits hold."""
        await self.session.execute(select(User.id).where(User.id == user_id).with_for_update())

    async def is_busy(self, user_id: int) -> bool:
        query = select(Generation.id).where(
            Generation.user_id == user_id,
            Generation.status.in_([GenerationStatus.PENDING, GenerationStatus.PROCESSING]),
        )
        return await self.session.scalar(query.limit(1)) is not None

    async def count_today(self, user_id: int) -> int:
        query = select(func.count()).where(
            Generation.user_id == user_id,
            Generation.created_at >= today_start(),
            # A failure that cost nothing does not count.
            or_(Generation.status != GenerationStatus.FAILED, Generation.input_tokens > 0),
        )
        return await self.session.scalar(query) or 0

    async def spent_today(self) -> Decimal:
        query = select(func.sum(Generation.cost_usd)).where(Generation.created_at >= today_start())
        return await self.session.scalar(query) or Decimal(0)
