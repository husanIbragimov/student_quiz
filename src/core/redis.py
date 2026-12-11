from redis.asyncio import Redis

from src.core.config import settings

# One client (and one connection pool) for the whole process.
redis_client = Redis.from_url(
    settings.REDIS_URL,
    decode_responses=True,
    max_connections=50,
    socket_timeout=3,
    socket_connect_timeout=3,
)
