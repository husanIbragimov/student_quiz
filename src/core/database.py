import logging
import time
from collections.abc import AsyncIterator, Iterator
from contextlib import contextmanager
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

from src.core.config import settings

logger = logging.getLogger(__name__)

ENGINE_OPTIONS = {
    "pool_size": settings.DB_POOL_SIZE,
    "max_overflow": settings.DB_MAX_OVERFLOW,
    "pool_timeout": settings.DB_POOL_TIMEOUT,  # fail fast instead of hanging
    "pool_recycle": 1800,
    "pool_pre_ping": True,  # replace dead connections
    "connect_args": {
        "connect_timeout": 5,
        # The database itself kills runaway queries and forgotten transactions.
        "options": (
            f"-c statement_timeout={settings.DB_STATEMENT_TIMEOUT_MS} "
            "-c idle_in_transaction_session_timeout=60000"
        ),
    },
}


def log_slow_queries(engine: Engine) -> None:
    @event.listens_for(engine, "before_cursor_execute")
    def start_timer(conn, cursor, statement, parameters, context, executemany):
        context.query_started_at = time.perf_counter()

    @event.listens_for(engine, "after_cursor_execute")
    def check_timer(conn, cursor, statement, parameters, context, executemany):
        elapsed_ms = (time.perf_counter() - context.query_started_at) * 1000
        if elapsed_ms > settings.DB_SLOW_QUERY_MS:
            # Parameters are not logged: they may hold personal data.
            logger.warning("Slow query (%.0f ms): %s", elapsed_ms, statement)


# ---------- API (async) ----------
engine = create_async_engine(settings.database_url, **ENGINE_OPTIONS)
log_slow_queries(engine.sync_engine)
session_factory = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    """One session per request. Closing it rolls back whatever was not committed."""
    async with session_factory() as session:
        yield session


# scope="function": the connection returns to the pool before the response is sent.
SessionDep = Annotated[AsyncSession, Depends(get_session, scope="function")]


# ---------- Celery workers (sync) ----------
@lru_cache
def get_sync_engine() -> Engine:
    # Created on first use, so every forked worker process owns its connections.
    sync_engine = create_engine(
        settings.database_url, **(ENGINE_OPTIONS | {"pool_size": 1, "max_overflow": 1})
    )
    log_slow_queries(sync_engine)
    return sync_engine


@contextmanager
def worker_session() -> Iterator[Session]:
    """Session for a Celery task: commits on success, rolls back on error."""
    with Session(get_sync_engine()) as session, session.begin():
        yield session
