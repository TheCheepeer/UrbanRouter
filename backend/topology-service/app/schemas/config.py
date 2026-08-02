"""Schema e loader para configuração de fontes GTFS do providers.json."""

import json
import logging
from pathlib import Path

from pydantic import BaseModel, computed_field, field_validator

from app.config.settings import settings

logger = logging.getLogger(__name__)


class LineCodeExtractorConfig(BaseModel):
    """Configuração para extração dinâmica do código da linha."""

    target_field: str
    regex: str
    condition_field: str | None = None
    condition_regex: str | None = None


class GtfsSourceConfig(BaseModel):
    """Uma entrada do array gtfs_sources no providers.json."""

    id: str
    item_id: str
    detection_url: str  # Template com {item_id}
    download_url: str  # Template com {item_id}
    route_type_mapping: dict[str, str]  # ex: {"702": "BRT", "700": "BUS"}
    agency_mode_mapping: dict[str, str] | None = None  # ex: {"20001": "BRT"}
    line_code_extractor: LineCodeExtractorConfig | None = None

    @computed_field
    @property
    def resolved_detection_url(self) -> str:
        """URL de detecção com {item_id} substituído pelo valor real."""
        return self.detection_url.format(item_id=self.item_id)

    @computed_field
    @property
    def resolved_download_url(self) -> str:
        """URL de download com {item_id} substituído pelo valor real."""
        return self.download_url.format(item_id=self.item_id)

    @field_validator("route_type_mapping")
    @classmethod
    def validate_route_type_mapping_not_empty(
        cls, v: dict[str, str]
    ) -> dict[str, str]:
        """Garante que route_type_mapping não está vazio."""
        if not v:
            raise ValueError("route_type_mapping must not be empty")
        return v


async def load_gtfs_sources() -> list[tuple[str, GtfsSourceConfig]]:
    """Busca as configurações do config-service.

    Retorna:
        Lista de tuplas (region_id, GtfsSourceConfig) para fontes válidas.
    """
    import httpx
    
    url = f"{settings.CONFIG_SERVICE_URL}/v1/topology/gtfs-sources"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url)
            response.raise_for_status()
            nodes = response.json()
    except Exception as e:
        logger.error(
            "Failed to fetch GTFS sources from config-service",
            extra={"url": url, "error": str(e)},
        )
        return []

    sources: list[tuple[str, GtfsSourceConfig]] = []

    for node in nodes:
        region_id = node.get("id")
        gtfs_sources = node.get("config_metadata", {}).get("gtfs_sources") or node.get("metadata", {}).get("gtfs_sources")
        if not gtfs_sources:
            continue

        for raw_source in gtfs_sources:
            route_type_mapping = raw_source.get("route_type_mapping")
            if not route_type_mapping:
                logger.error(
                    "Skipping GTFS source: route_type_mapping is missing or empty",
                    extra={
                        "region_id": region_id,
                        "source_id": raw_source.get("id", "unknown"),
                    },
                )
                continue

            try:
                source_config = GtfsSourceConfig(**raw_source)
                sources.append((region_id, source_config))
                logger.info(
                    "Loaded GTFS source",
                    extra={
                        "region_id": region_id,
                        "source_id": source_config.id,
                        "detection_url": source_config.resolved_detection_url,
                    },
                )
            except Exception as e:
                logger.error(
                    "Skipping invalid GTFS source configuration",
                    extra={
                        "region_id": region_id,
                        "source_id": raw_source.get("id", "unknown"),
                        "error": str(e),
                    },
                )
                continue

    logger.info(
        "GTFS sources loaded",
        extra={"total_sources": len(sources)},
    )
    return sources
