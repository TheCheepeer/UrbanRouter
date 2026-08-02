"""Repository for ETL processing state persistence."""

import logging
from datetime import UTC, datetime
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.etl_state import EtlStateModel

logger = logging.getLogger(__name__)


class EtlStateRepository:
    """Handles persistence of ETL processing state per region and source."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_last_modified(
        self, region_id: str, source_id: str
    ) -> Optional[datetime]:
        """Get the last processed modified timestamp for a region/source pair.

        Returns None if no state exists for that region/source combination.
        """
        stmt = select(EtlStateModel.last_modified).where(
            EtlStateModel.region_id == region_id,
            EtlStateModel.source_id == source_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row

    async def save_state(
        self,
        region_id: str,
        source_id: str,
        modified: datetime,
        stats: dict[str, Any],
    ) -> None:
        """Persist ETL processing state using upsert (INSERT ON CONFLICT UPDATE).

        Args:
            region_id: The region identifier.
            source_id: The GTFS source identifier.
            modified: The last_modified timestamp from the GTFS source.
            stats: Processing statistics dict with keys:
                - total_shapes (int)
                - total_stops (int)
                - total_routes (int)
                - errors (optional list of error strings)

        Sets last_run_at to now(). Sets last_success_at to now() only if
        errors is empty or None.
        """
        now = datetime.now(UTC)
        errors = stats.get("errors") or None

        values: dict[str, Any] = {
            "region_id": region_id,
            "source_id": source_id,
            "last_modified": modified,
            "last_run_at": now,
            "total_shapes": stats.get("total_shapes", 0),
            "total_stops": stats.get("total_stops", 0),
            "total_routes": stats.get("total_routes", 0),
            "errors": errors,
        }

        # Set last_success_at only if there are no errors
        if not errors:
            values["last_success_at"] = now

        stmt = insert(EtlStateModel).values(values)
        update_set: dict[str, Any] = {
            "last_modified": stmt.excluded.last_modified,
            "last_run_at": stmt.excluded.last_run_at,
            "total_shapes": stmt.excluded.total_shapes,
            "total_stops": stmt.excluded.total_stops,
            "total_routes": stmt.excluded.total_routes,
            "errors": stmt.excluded.errors,
        }

        # Only update last_success_at if no errors in this run
        if not errors:
            update_set["last_success_at"] = stmt.excluded.last_success_at

        stmt = stmt.on_conflict_do_update(
            index_elements=["region_id", "source_id"],
            set_=update_set,
        )

        await self._session.execute(stmt)
        await self._session.flush()

        logger.info(
            "Saved ETL state for region=%s, source=%s (modified=%s, shapes=%d, stops=%d, routes=%d, errors=%s)",
            region_id,
            source_id,
            modified.isoformat(),
            stats.get("total_shapes", 0),
            stats.get("total_stops", 0),
            stats.get("total_routes", 0),
            len(errors) if errors else 0,
        )
