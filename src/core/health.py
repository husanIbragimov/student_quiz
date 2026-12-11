from fastapi import APIRouter
from sqlalchemy import text

from src.core.database import SessionDep
from src.core.redis import redis_client

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
async def live() -> dict[str, str]:
    """The process is running."""
    return {"status": "ok"}


@router.get("/ready")
async def ready(session: SessionDep) -> dict[str, str]:
    """The process can serve requests: the database and Redis answer."""
    await session.execute(text("SELECT 1"))
    await redis_client.ping()
    return {"status": "ok"}
