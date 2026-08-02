import logging

import redis.asyncio as redis

from app.config.settings import settings

logger = logging.getLogger(__name__)


class RedisClient:
    """Singleton de conexão Redis assíncrona para o Topology Service."""

    def __init__(self):
        self._redis: redis.Redis | None = None

    @property
    def instance(self) -> redis.Redis:
        """Retorna a instância Redis ativa. Levanta erro se não conectado."""
        if self._redis is None:
            raise RuntimeError("Redis não conectado. Chame connect() primeiro.")
        return self._redis

    async def connect(self) -> None:
        """Estabelece conexão com o Redis."""
        try:
            self._redis = redis.from_url(
                settings.redis_dsn,
                decode_responses=True,
            )
            await self._redis.ping()
            logger.info("Conexão com Redis estabelecida.")
        except Exception as e:
            logger.error(f"Erro ao conectar no Redis: {e}")
            raise

    async def disconnect(self) -> None:
        """Fecha a conexão com o Redis."""
        if self._redis:
            await self._redis.aclose()
            self._redis = None
            logger.info("Conexão com Redis encerrada.")

    @property
    def is_connected(self) -> bool:
        """Verifica se há uma conexão ativa."""
        return self._redis is not None


# Instância singleton global
redis_client = RedisClient()
