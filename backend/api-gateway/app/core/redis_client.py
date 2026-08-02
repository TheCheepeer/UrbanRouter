from redis.asyncio import Redis, from_url
from app.config.settings import settings

class RedisClient:
    def __init__(self):
        self._redis: Redis | None = None

    async def connect(self):
        if settings.REDIS_URL:
            self._redis = from_url(settings.REDIS_URL, decode_responses=True)

    async def disconnect(self):
        if self._redis:
            await self._redis.aclose()

    @property
    def redis_instance(self) -> Redis | None:
        return self._redis

redis_client = RedisClient()
