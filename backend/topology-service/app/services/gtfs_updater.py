"""GTFS Updater — check GTFS sources for updates.

Iterates over all configured GTFS sources, checks if the remote
`modified` timestamp is newer than the last processed one, and
dispatches the ETL pipeline when an update is detected.
"""

import logging
from datetime import UTC, datetime

import httpx

from app.core.database import AsyncSessionLocal
from app.repositories.etl_state_repository import EtlStateRepository
from app.schemas.config import GtfsSourceConfig, load_gtfs_sources
from app.services.etl_pipeline import EtlPipeline

logger = logging.getLogger(__name__)


class GtfsUpdater:
    """Checks GTFS sources for updates."""

    async def check_all_sources(self) -> None:
        """Load providers.json and check each GTFS source for updates.

        Each source is processed independently — exceptions are caught
        per source, logged, and processing continues with the next source.
        """
        sources = await load_gtfs_sources()

        if not sources:
            logger.warning("No GTFS sources found in providers.json")
            return

        logger.info(
            "Scheduler checking all sources",
            extra={"total_sources": len(sources)},
        )

        for region_id, source in sources:
            try:
                triggered = await self.check_source(region_id, source)
                if triggered:
                    logger.info(
                        "ETL dispatched for source",
                        extra={
                            "region_id": region_id,
                            "source_id": source.id,
                        },
                    )
                else:
                    logger.info(
                        "No update needed for source",
                        extra={
                            "region_id": region_id,
                            "source_id": source.id,
                        },
                    )
            except Exception as e:
                logger.error(
                    "Failed to check/process source — skipping",
                    extra={
                        "region_id": region_id,
                        "source_id": source.id,
                        "error": f"{type(e).__name__}: {e}",
                    },
                    exc_info=True,
                )
                continue

    async def check_source(
        self, region_id: str, source: GtfsSourceConfig
    ) -> bool:
        """Check a single GTFS source and dispatch ETL if updated.

        Fetches the detection_url to get the `modified` timestamp,
        compares with the last processed timestamp from the database,
        and runs the ETL pipeline if the source has been updated.

        Args:
            region_id: The region identifier (e.g. "br-rj-rio").
            source: The GTFS source configuration.

        Returns:
            True if ETL was dispatched, False otherwise.
        """
        # Fetch remote modified timestamp
        modified_remote = await self._fetch_modified(source)

        if modified_remote is None:
            logger.warning(
                "Could not fetch modified timestamp — skipping source",
                extra={
                    "region_id": region_id,
                    "source_id": source.id,
                    "detection_url": source.resolved_detection_url,
                },
            )
            return False

        # Get last processed timestamp from database
        async with AsyncSessionLocal() as session:
            state_repo = EtlStateRepository(session)
            last_processed = await state_repo.get_last_modified(
                region_id, source.id
            )

        # Compare: dispatch ETL if remote is newer (or no previous state)
        if last_processed is None or modified_remote > last_processed:
            logger.info(
                "Source updated — dispatching ETL",
                extra={
                    "region_id": region_id,
                    "source_id": source.id,
                    "modified_remote": modified_remote.isoformat(),
                    "last_processed": (
                        last_processed.isoformat() if last_processed else None
                    ),
                },
            )
            pipeline = EtlPipeline()
            await pipeline.run(region_id, source, modified_remote=modified_remote)
            return True

        logger.info(
            "Source not updated — no ETL needed",
            extra={
                "region_id": region_id,
                "source_id": source.id,
                "modified_remote": modified_remote.isoformat(),
                "last_processed": last_processed.isoformat(),
            },
        )
        return False

    async def _fetch_modified(
        self, source: GtfsSourceConfig
    ) -> datetime | None:
        """GET the detection_url and extract the `modified` field.

        The ArcGIS REST API returns a JSON object with a `modified` field
        containing a Unix timestamp in milliseconds.

        Returns:
            datetime (UTC) of the modified timestamp, or None on failure.
        """
        url = source.resolved_detection_url

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(url)
                response.raise_for_status()

            data = response.json()
            modified_ms = data.get("modified")

            if modified_ms is None:
                logger.warning(
                    "No 'modified' field in detection response",
                    extra={
                        "source_id": source.id,
                        "url": url,
                        "response_keys": list(data.keys()),
                    },
                )
                return None

            # ArcGIS returns Unix timestamp in milliseconds
            modified_dt = datetime.fromtimestamp(
                modified_ms / 1000.0, tz=UTC
            )
            return modified_dt

        except httpx.HTTPStatusError as e:
            logger.error(
                "HTTP error fetching detection URL",
                extra={
                    "source_id": source.id,
                    "url": url,
                    "status_code": e.response.status_code,
                    "error": str(e),
                },
            )
            return None
        except httpx.RequestError as e:
            logger.error(
                "Network error fetching detection URL",
                extra={
                    "source_id": source.id,
                    "url": url,
                    "error": f"{type(e).__name__}: {e}",
                },
            )
            return None
        except (ValueError, TypeError, KeyError) as e:
            logger.error(
                "Failed to parse detection response",
                extra={
                    "source_id": source.id,
                    "url": url,
                    "error": f"{type(e).__name__}: {e}",
                },
            )
            return None
