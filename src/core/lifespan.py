from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import FastAPI

from src.core.database import engine
from src.core.redis import redis_client
from src.integrations.http import http_client


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Closes every shared connection on shutdown, even if closing one of them fails."""
    async with AsyncExitStack() as stack:
        stack.push_async_callback(engine.dispose)
        stack.push_async_callback(redis_client.aclose)
        stack.push_async_callback(http_client.aclose)
        yield
