"""Redis Client Configuration."""

import redis.asyncio as redis
from redis.asyncio import Redis

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class RedisManager:
    """Manages Redis connections."""

    def __init__(self) -> None:
        self._client: Redis | None = None
        self._pool: redis.ConnectionPool | None = None

    def initialize(self) -> None:
        """Initialize Redis connection pool."""
        if self._pool is not None:
            return

        self._pool = redis.ConnectionPool.from_url(
            settings.redis_url,
            max_connections=settings.redis_max_connections,
            decode_responses=True,
        )
        self._client = redis.Redis(connection_pool=self._pool)
        logger.info("Redis connection pool initialized")

    @property
    def client(self) -> Redis:
        """Get Redis client."""
        if self._client is None:
            self.initialize()
        return self._client

    async def close(self) -> None:
        """Close Redis connections."""
        if self._pool is not None:
            await self._pool.disconnect()
            self._pool = None
            self._client = None
            logger.info("Redis connection pool closed")

    async def health_check(self) -> bool:
        """Check Redis connectivity."""
        try:
            await self.client.ping()
            return True
        except Exception as e:
            logger.error("Redis health check failed", error=str(e))
            return False


redis_manager = RedisManager()


async def get_redis() -> Redis:
    """FastAPI dependency for Redis client."""
    return redis_manager.client