"""Repository for topology data persistence using PostgreSQL upserts."""

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.topology_calendar import TopologyCalendarModel
from app.models.topology_calendar_date import TopologyCalendarDateModel
from app.models.topology_connection import TopologyConnectionModel
from app.models.topology_frequency import TopologyFrequencyModel
from app.models.topology_route import TopologyRouteModel
from app.models.topology_route_stop import TopologyRouteStopModel
from app.models.topology_shape import TopologyShapeModel
from app.models.topology_stop import TopologyStopModel

logger = logging.getLogger(__name__)

# Default batch size for chunked upserts
DEFAULT_BATCH_SIZE = 500


class TopologyRepository:
    """Handles persistence of topology data to PostGIS via batch upserts."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert_shapes(
        self, shapes: list[dict[str, Any]], region_id: str
    ) -> int:
        """Upsert shape records. Returns count of rows affected.

        Conflict target: (shape_id, region_id)
        """
        if not shapes:
            return 0

        total = 0
        for batch in _chunked(shapes, DEFAULT_BATCH_SIZE):
            stmt = insert(TopologyShapeModel).values(batch)
            stmt = stmt.on_conflict_do_update(
                index_elements=["shape_id", "region_id"],
                set_={
                    "route_id": stmt.excluded.route_id,
                    "line_code": stmt.excluded.line_code,
                    "mode": stmt.excluded.mode,
                    "source_id": stmt.excluded.source_id,
                    "geom": stmt.excluded.geom,
                    "is_active": True,
                    "updated_at": func.now(),
                },
            )
            result = await self._session.execute(stmt)
            total += result.rowcount
        await self._session.flush()
        logger.debug("Upserted %d shapes for region %s", total, region_id)
        return total

    async def upsert_stops(
        self, stops: list[dict[str, Any]], region_id: str
    ) -> int:
        """Upsert stop records. Returns count of rows affected.

        Conflict target: (stop_id, region_id)
        """
        if not stops:
            return 0

        total = 0
        for batch in _chunked(stops, DEFAULT_BATCH_SIZE):
            stmt = insert(TopologyStopModel).values(batch)
            stmt = stmt.on_conflict_do_update(
                index_elements=["stop_id", "region_id"],
                set_={
                    "stop_name": stmt.excluded.stop_name,
                    "geom": stmt.excluded.geom,
                    "location_type": stmt.excluded.location_type,
                    "source_id": stmt.excluded.source_id,
                    "is_active": True,
                    "updated_at": func.now(),
                },
            )
            result = await self._session.execute(stmt)
            total += result.rowcount
        await self._session.flush()
        logger.debug("Upserted %d stops for region %s", total, region_id)
        return total

    async def upsert_routes(
        self, routes: list[dict[str, Any]], region_id: str
    ) -> int:
        """Upsert route records. Returns count of rows affected.

        Conflict target: (route_id, region_id)
        """
        if not routes:
            return 0

        total = 0
        for batch in _chunked(routes, DEFAULT_BATCH_SIZE):
            stmt = insert(TopologyRouteModel).values(batch)
            stmt = stmt.on_conflict_do_update(
                index_elements=["route_id", "region_id"],
                set_={
                    "line_code": stmt.excluded.line_code,
                    "route_long_name": stmt.excluded.route_long_name,
                    "route_color": stmt.excluded.route_color,
                    "route_type": stmt.excluded.route_type,
                    "mode": stmt.excluded.mode,
                    "source_id": stmt.excluded.source_id,
                    "is_active": True,
                    "updated_at": func.now(),
                },
            )
            result = await self._session.execute(stmt)
            total += result.rowcount
        await self._session.flush()
        logger.debug("Upserted %d routes for region %s", total, region_id)
        return total

    async def upsert_connections(
        self, connections: list[dict[str, Any]], region_id: str
    ) -> int:
        """Upsert connection records. Returns count of rows affected.

        Conflict target: (from_stop_id, to_stop_id, route_id, region_id)
        Uses a composite unique constraint since the table has an auto-increment PK.
        """
        if not connections:
            return 0

        total = 0
        for batch in _chunked(connections, DEFAULT_BATCH_SIZE):
            # Remove 'id' from values if present — let the DB handle auto-increment
            cleaned = [{k: v for k, v in row.items() if k != "id"} for row in batch]
            stmt = insert(TopologyConnectionModel).values(cleaned)
            stmt = stmt.on_conflict_do_update(
                index_elements=[
                    "from_stop_id",
                    "to_stop_id",
                    "route_id",
                    "region_id",
                ],
                set_={
                    "shape_id": stmt.excluded.shape_id,
                    "mode": stmt.excluded.mode,
                    "sequence_order": stmt.excluded.sequence_order,
                    "distance_meters": stmt.excluded.distance_meters,
                    "source_id": stmt.excluded.source_id,
                    "is_active": True,
                    "updated_at": func.now(),
                },
            )
            result = await self._session.execute(stmt)
            total += result.rowcount
        await self._session.flush()
        logger.debug("Upserted %d connections for region %s", total, region_id)
        return total

    async def upsert_route_stops(
        self, route_stops: list[dict[str, Any]], region_id: str
    ) -> int:
        """Upsert route-stop association records. Returns count of rows affected.

        Conflict target: (route_id, stop_id, region_id)
        Uses a composite unique constraint since the table has an auto-increment PK.
        """
        if not route_stops:
            return 0

        total = 0
        for batch in _chunked(route_stops, DEFAULT_BATCH_SIZE):
            # Remove 'id' from values if present — let the DB handle auto-increment
            cleaned = [{k: v for k, v in row.items() if k != "id"} for row in batch]
            stmt = insert(TopologyRouteStopModel).values(cleaned)
            stmt = stmt.on_conflict_do_update(
                index_elements=["route_id", "stop_id", "region_id"],
                set_={
                    "line_code": stmt.excluded.line_code,
                    "mode": stmt.excluded.mode,
                    "stop_sequence": stmt.excluded.stop_sequence,
                    "source_id": stmt.excluded.source_id,
                    "is_active": True,
                    "updated_at": func.now(),
                },
            )
            result = await self._session.execute(stmt)
            total += result.rowcount
        await self._session.flush()
        logger.debug("Upserted %d route_stops for region %s", total, region_id)
        return total

    async def upsert_calendar(
        self, calendars: list[dict[str, Any]], region_id: str
    ) -> int:
        """Upsert calendar records. Returns count of rows affected.

        Conflict target: (service_id, region_id)
        """
        if not calendars:
            return 0

        total = 0
        for batch in _chunked(calendars, DEFAULT_BATCH_SIZE):
            stmt = insert(TopologyCalendarModel).values(batch)
            stmt = stmt.on_conflict_do_update(
                index_elements=["service_id", "region_id"],
                set_={
                    "monday": stmt.excluded.monday,
                    "tuesday": stmt.excluded.tuesday,
                    "wednesday": stmt.excluded.wednesday,
                    "thursday": stmt.excluded.thursday,
                    "friday": stmt.excluded.friday,
                    "saturday": stmt.excluded.saturday,
                    "sunday": stmt.excluded.sunday,
                    "start_date": stmt.excluded.start_date,
                    "end_date": stmt.excluded.end_date,
                    "source_id": stmt.excluded.source_id,
                    "is_active": True,
                    "updated_at": func.now(),
                },
            )
            result = await self._session.execute(stmt)
            total += result.rowcount
        await self._session.flush()
        logger.debug("Upserted %d calendar entries for region %s", total, region_id)
        return total

    async def upsert_calendar_dates(
        self, calendar_dates: list[dict[str, Any]], region_id: str
    ) -> int:
        """Upsert calendar date exception records. Returns count of rows affected.

        Conflict target: (service_id, date, region_id)
        """
        if not calendar_dates:
            return 0

        total = 0
        for batch in _chunked(calendar_dates, DEFAULT_BATCH_SIZE):
            stmt = insert(TopologyCalendarDateModel).values(batch)
            stmt = stmt.on_conflict_do_update(
                index_elements=["service_id", "date", "region_id"],
                set_={
                    "exception_type": stmt.excluded.exception_type,
                    "source_id": stmt.excluded.source_id,
                    "is_active": True,
                    "updated_at": func.now(),
                },
            )
            result = await self._session.execute(stmt)
            total += result.rowcount
        await self._session.flush()
        logger.debug(
            "Upserted %d calendar_dates for region %s", total, region_id
        )
        return total

    async def upsert_frequencies(
        self, frequencies: list[dict[str, Any]], region_id: str
    ) -> int:
        """Upsert frequency records. Returns count of rows affected.

        Conflict target: (trip_id, start_time, region_id)
        """
        if not frequencies:
            return 0

        total = 0
        for batch in _chunked(frequencies, DEFAULT_BATCH_SIZE):
            stmt = insert(TopologyFrequencyModel).values(batch)
            stmt = stmt.on_conflict_do_update(
                index_elements=["trip_id", "start_time", "region_id"],
                set_={
                    "end_time": stmt.excluded.end_time,
                    "headway_secs": stmt.excluded.headway_secs,
                    "exact_times": stmt.excluded.exact_times,
                    "source_id": stmt.excluded.source_id,
                    "is_active": True,
                    "updated_at": func.now(),
                },
            )
            result = await self._session.execute(stmt)
            total += result.rowcount
        await self._session.flush()
        logger.debug("Upserted %d frequencies for region %s", total, region_id)
        return total


    # ─── Soft-delete and lifecycle methods ───────────────────────────────

    # All topology tables that participate in the soft-delete lifecycle
    _ALL_TOPOLOGY_TABLES = [
        TopologyShapeModel,
        TopologyStopModel,
        TopologyRouteModel,
        TopologyConnectionModel,
        TopologyRouteStopModel,
        TopologyCalendarModel,
        TopologyCalendarDateModel,
        TopologyFrequencyModel,
    ]

    async def soft_delete_stale(
        self, region_id: str, source_id: str, cycle_start: datetime
    ) -> dict[str, int]:
        """Mark is_active=false for records not updated during the current ETL cycle.

        Records with updated_at < cycle_start for the given region_id and source_id
        are considered stale (absent from the latest GTFS) and are deactivated.

        Returns a dict mapping table name → count of deactivated records.
        """
        counts: dict[str, int] = {}

        for model in self._ALL_TOPOLOGY_TABLES:
            stmt = (
                update(model)
                .where(
                    model.region_id == region_id,
                    model.source_id == source_id,
                    model.is_active == True,  # noqa: E712
                    model.updated_at < cycle_start,
                )
                .values(is_active=False)
            )
            result = await self._session.execute(stmt)
            table_name = model.__tablename__
            counts[table_name] = result.rowcount
            if result.rowcount > 0:
                logger.info(
                    "Soft-deleted %d records from %s (region=%s, source=%s)",
                    result.rowcount,
                    table_name,
                    region_id,
                    source_id,
                )

        await self._session.flush()
        return counts

    async def get_inactive_keys(
        self, region_id: str, source_id: str, cycle_start: datetime
    ) -> list[str]:
        """Return Redis keys that should be removed after soft-delete.

        Queries shapes and route_stops that were just deactivated (is_active=false,
        updated_at < cycle_start) to build Redis key patterns:
          - For shapes: topology:{region_id}:{mode}:shape:{line_code}
          - For route_stops: topology:{region_id}:{mode}:stops:{line_code}
        """
        keys: list[str] = []

        # Get shape keys from deactivated shapes
        shape_stmt = (
            select(TopologyShapeModel.mode, TopologyShapeModel.line_code)
            .where(
                TopologyShapeModel.region_id == region_id,
                TopologyShapeModel.source_id == source_id,
                TopologyShapeModel.is_active == False,  # noqa: E712
                TopologyShapeModel.updated_at < cycle_start,
            )
            .distinct()
        )
        shape_result = await self._session.execute(shape_stmt)
        for row in shape_result:
            mode, line_code = row.mode, row.line_code
            if mode and line_code:
                keys.append(f"topology:{region_id}:{mode}:shape:{line_code}")

        # Get stop keys from deactivated route_stops
        route_stop_stmt = (
            select(TopologyRouteStopModel.mode, TopologyRouteStopModel.line_code)
            .where(
                TopologyRouteStopModel.region_id == region_id,
                TopologyRouteStopModel.source_id == source_id,
                TopologyRouteStopModel.is_active == False,  # noqa: E712
                TopologyRouteStopModel.updated_at < cycle_start,
            )
            .distinct()
        )
        route_stop_result = await self._session.execute(route_stop_stmt)
        for row in route_stop_result:
            mode, line_code = row.mode, row.line_code
            if mode and line_code:
                keys.append(f"topology:{region_id}:{mode}:stops:{line_code}")

        logger.debug(
            "Found %d Redis keys to remove for region=%s, source=%s",
            len(keys),
            region_id,
            source_id,
        )
        return keys

    async def hard_delete_inactive(self, older_than_days: int = 90) -> int:
        """Physically delete records with is_active=false older than N days.

        Removes records where is_active=false and updated_at < (now - older_than_days).
        Returns total count of deleted records across all tables.
        """
        cutoff = datetime.now(UTC) - timedelta(days=older_than_days)
        total_deleted = 0

        for model in self._ALL_TOPOLOGY_TABLES:
            stmt = delete(model).where(
                model.is_active == False,  # noqa: E712
                model.updated_at < cutoff,
            )
            result = await self._session.execute(stmt)
            if result.rowcount > 0:
                logger.info(
                    "Hard-deleted %d inactive records from %s (older than %d days)",
                    result.rowcount,
                    model.__tablename__,
                    older_than_days,
                )
                total_deleted += result.rowcount

        await self._session.flush()
        logger.info("Total hard-deleted records: %d", total_deleted)
        return total_deleted


def _chunked(items: list, size: int):
    """Yield successive chunks of `size` from `items`."""
    for i in range(0, len(items), size):
        yield items[i : i + size]
