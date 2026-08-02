"""Publicação de geometrias de topologia no Redis para consumo pelo frontend."""

import logging

import orjson
import redis.asyncio as redis

logger = logging.getLogger(__name__)


class RedisPublisher:
    """Publica geometrias no Redis para consumo pelo frontend.

    Chaves seguem o padrão:
        topology:{region_id}:{mode}:shape:{line_code}  → GeoJSON Feature (LineString)
        topology:{region_id}:{mode}:stops:{line_code}  → GeoJSON FeatureCollection (Points)

    Sem TTL — dados estáticos persistem até atualização explícita pelo ETL.
    """

    def __init__(self, redis_client: redis.Redis) -> None:
        self._redis = redis_client

    async def publish_shape(
        self, region_id: str, mode: str, line_code: str, geojson: dict
    ) -> None:
        """SET topology:{region_id}:{mode}:shape:{line_code} → GeoJSON serializado."""
        key = f"topology:{region_id}:{mode}:shape:{line_code}"
        value = orjson.dumps(geojson)
        await self._redis.set(key, value)
        logger.debug("Publicado shape: %s", key)

    async def publish_stops(
        self, region_id: str, mode: str, line_code: str, feature_collection: dict
    ) -> None:
        """SET topology:{region_id}:{mode}:stops:{line_code} → FeatureCollection serializado."""
        key = f"topology:{region_id}:{mode}:stops:{line_code}"
        value = orjson.dumps(feature_collection)
        await self._redis.set(key, value)
        logger.debug("Publicado stops: %s", key)

    async def remove_key(self, key: str) -> None:
        """DEL de chave específica (usado no soft-delete cleanup)."""
        await self._redis.delete(key)
        logger.debug("Removida chave: %s", key)

    async def bulk_publish(self, entries: list[tuple[str, dict]]) -> None:
        """Pipeline Redis para publicação em lote.

        Args:
            entries: Lista de tuplas (key, value_dict) a serem publicadas via SET.
        """
        if not entries:
            return

        pipe = self._redis.pipeline()
        for key, value in entries:
            pipe.set(key, orjson.dumps(value))
        await pipe.execute()
        logger.debug("Bulk publish: %d entradas publicadas via pipeline", len(entries))
