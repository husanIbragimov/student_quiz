import logging

from fastapi import Request
from redis.exceptions import RedisError

from src.core.exceptions import TooManyRequestsError
from src.core.redis import redis_client

logger = logging.getLogger(__name__)


class RateLimit:
    """Usage: dependencies=[Depends(RateLimit(times=5, seconds=60))]"""

    def __init__(self, times: int, seconds: int) -> None:
        self.times = times
        self.seconds = seconds

    async def __call__(self, request: Request) -> None:
        ip = request.client.host if request.client else "unknown"
        await self.check(request, ip)

    async def check(self, request: Request, who: str) -> None:
        key = f"rate:{request.scope['route'].path}:{who}"
        try:
            async with redis_client.pipeline(transaction=True) as pipe:
                pipe.set(key, 0, ex=self.seconds, nx=True)
                pipe.incr(key)
                _, count = await pipe.execute()
        except RedisError:
            logger.warning("Rate limit skipped: Redis is unavailable")
            return
        if count > self.times:
            raise TooManyRequestsError
