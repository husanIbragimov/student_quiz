import logging
from collections.abc import Awaitable, Callable

from pydantic import BaseModel
from redis.exceptions import RedisError

from src.core.redis import redis_client

logger = logging.getLogger(__name__)


class Cache:
    """Read-through cache for Pydantic models.

    If Redis is down the app keeps working, only slower.
    `clear()` raises the version, so all old keys become unreachable and expire by TTL.
    """

    def __init__(self, namespace: str, ttl: int = 300) -> None:
        self.version_key = f"cache:{namespace}:version"
        self.namespace = namespace
        self.ttl = ttl

    async def get_or_set[T: BaseModel](
        self, key: str, schema: type[T], load: Callable[[], Awaitable[T]]
    ) -> T:
        try:
            # Read before load(): data loaded before a clear() cannot land in the new version.
            version = await redis_client.get(self.version_key) or 0
            full_key = f"cache:{self.namespace}:{version}:{key}"
            if cached := await redis_client.get(full_key):
                return schema.model_validate_json(cached)
        except RedisError:
            logger.warning("Cache read failed: %s", key)
            return await load()

        value = await load()
        try:
            await redis_client.set(full_key, value.model_dump_json(), ex=self.ttl)
        except RedisError:
            logger.warning("Cache write failed: %s", key)
        return value

    async def clear(self) -> None:
        try:
            await redis_client.incr(self.version_key)
        except RedisError:
            logger.error("Cache clear failed: %s stays stale up to %ss", self.namespace, self.ttl)
