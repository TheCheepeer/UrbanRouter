"""ETL Pipeline orchestrator — coordinates Extract, Transform, Load stages.

Downloads GTFS data, parses and normalizes it into topology models,
persists to PostGIS, manages soft-delete lifecycle, and publishes to Redis.
"""

import logging
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime

from geoalchemy2.shape import from_shape
from shapely.geometry import mapping

from app.core.database import AsyncSessionLocal
from app.core.redis_client import redis_client
from app.repositories.etl_state_repository import EtlStateRepository
from app.repositories.topology_repository import TopologyRepository
from app.schemas.config import GtfsSourceConfig
from app.services.gtfs_downloader import GtfsDownloader
from app.services.gtfs_parser import GtfsParser
from app.services.normalizer import Normalizer
from app.services.redis_publisher import RedisPublisher

logger = logging.getLogger(__name__)


@dataclass
class EtlResult:
    """Result of a complete ETL pipeline run."""

    total_shapes: int = 0
    total_stops: int = 0
    total_routes: int = 0
    total_connections: int = 0
    total_route_stops: int = 0
    errors: list[str] = field(default_factory=list)


class EtlPipeline:
    """Orchestrates the Extract-Transform-Load pipeline for GTFS data.

    Coordinates the full lifecycle:
      1. Download and extract GTFS ZIP
      2. Parse CSV files into domain objects
      3. Normalize into topology models (geometries, connections)
      4. Upsert to PostGIS
      5. Soft-delete stale records
      6. Publish new data to Redis
      7. Remove stale Redis keys
      8. Save ETL state
    """

    async def run(self, region_id: str, source: GtfsSourceConfig, modified_remote: datetime | None = None) -> EtlResult:
        """Execute the full ETL pipeline for a single GTFS source.

        Args:
            region_id: The region identifier (e.g. "br-rj-rio").
            source: The GTFS source configuration.
            modified_remote: The remote modified timestamp from ArcGIS (used for state persistence).

        Returns:
            EtlResult with processing statistics and any errors.
        """
        result = EtlResult()
        cycle_start = datetime.now(UTC)
        # Use the remote modified timestamp for state persistence (not cycle_start)
        self._modified_remote = modified_remote or cycle_start
        pipeline_start = time.monotonic()

        logger.info(
            "ETL pipeline started",
            extra={
                "region_id": region_id,
                "source_id": source.id,
                "cycle_start": cycle_start.isoformat(),
            },
        )

        try:
            # ─── EXTRACT ─────────────────────────────────────────────
            extract_start = time.monotonic()
            files = await self._extract(source)
            extract_elapsed = time.monotonic() - extract_start

            logger.info(
                "ETL extract stage complete",
                extra={
                    "region_id": region_id,
                    "source_id": source.id,
                    "files_extracted": len(files),
                    "elapsed_seconds": round(extract_elapsed, 2),
                },
            )

            # ─── TRANSFORM ───────────────────────────────────────────
            transform_start = time.monotonic()
            normalized = await self._transform(files, source, region_id)
            transform_elapsed = time.monotonic() - transform_start

            result.total_shapes = len(normalized["shapes"])
            result.total_stops = len(normalized["stops"])
            result.total_routes = len(normalized["routes"])
            result.total_connections = len(normalized["connections"])
            result.total_route_stops = len(normalized["route_stops"])

            logger.info(
                "ETL transform stage complete",
                extra={
                    "region_id": region_id,
                    "source_id": source.id,
                    "shapes": result.total_shapes,
                    "stops": result.total_stops,
                    "routes": result.total_routes,
                    "connections": result.total_connections,
                    "route_stops": result.total_route_stops,
                    "elapsed_seconds": round(transform_elapsed, 2),
                },
            )

            # ─── LOAD ────────────────────────────────────────────────
            load_start = time.monotonic()
            await self._load(normalized, region_id, source, cycle_start)
            load_elapsed = time.monotonic() - load_start

            logger.info(
                "ETL load stage complete",
                extra={
                    "region_id": region_id,
                    "source_id": source.id,
                    "elapsed_seconds": round(load_elapsed, 2),
                },
            )

            # ─── SAVE STATE ──────────────────────────────────────────
            await self._save_state(region_id, source, cycle_start, result)

        except Exception as e:
            error_msg = f"{type(e).__name__}: {e}"
            result.errors.append(error_msg)
            logger.error(
                "ETL pipeline failed",
                extra={
                    "region_id": region_id,
                    "source_id": source.id,
                    "error": error_msg,
                },
                exc_info=True,
            )
            # Save state with error
            await self._save_state_with_error(region_id, source, cycle_start, result)

        pipeline_elapsed = time.monotonic() - pipeline_start
        logger.info(
            "ETL pipeline finished",
            extra={
                "region_id": region_id,
                "source_id": source.id,
                "total_elapsed_seconds": round(pipeline_elapsed, 2),
                "shapes": result.total_shapes,
                "stops": result.total_stops,
                "routes": result.total_routes,
                "connections": result.total_connections,
                "route_stops": result.total_route_stops,
                "errors": len(result.errors),
            },
        )

        return result

    async def _extract(self, source: GtfsSourceConfig) -> dict[str, str]:
        """Download and extract GTFS ZIP from the source URL.

        Returns:
            Dictionary mapping filename → CSV content string.
        """
        downloader = GtfsDownloader()
        return await downloader.download_and_extract(source.resolved_download_url)

    async def _transform(
        self,
        files: dict[str, str],
        source: GtfsSourceConfig,
        region_id: str,
    ) -> dict[str, list]:
        """Parse all CSV files and normalize into topology models.

        Returns:
            Dictionary with keys: shapes, stops, routes, route_stops,
            connections, calendars, calendar_dates, frequencies.
            Each value is a list of dicts ready for upsert.
        """
        parser = GtfsParser()

        # Parse all GTFS files
        shapes_raw = parser.parse_shapes(files.get("shapes.txt", ""))
        routes_raw = parser.parse_routes(files.get("routes.txt", ""))
        stops_raw = parser.parse_stops(files.get("stops.txt", ""))
        trips_raw = parser.parse_trips(files.get("trips.txt", ""))
        stop_times_raw = parser.parse_stop_times(files.get("stop_times.txt", ""))
        frequencies_raw = parser.parse_frequencies(files.get("frequencies.txt", ""))
        calendar_raw = parser.parse_calendar(files.get("calendar.txt", ""))
        calendar_dates_raw = parser.parse_calendar_dates(
            files.get("calendar_dates.txt", "")
        )

        # Normalize
        normalizer = Normalizer(source, region_id, source.id)

        normalized_shapes = normalizer.build_shapes(shapes_raw, trips_raw, routes_raw)
        normalized_stops = normalizer.build_stops(stops_raw)
        normalized_route_stops = normalizer.build_route_stops(
            stop_times_raw, trips_raw, routes_raw
        )
        normalized_connections = normalizer.build_connections(
            stop_times_raw, trips_raw, routes_raw, stops_raw
        )
        normalized_calendars = normalizer.build_calendar(calendar_raw)
        normalized_calendar_dates = normalizer.build_calendar_dates(calendar_dates_raw)
        normalized_frequencies = normalizer.build_frequencies(frequencies_raw)

        # Build route dicts from routes_raw
        route_type_mapping = source.route_type_mapping
        agency_mode_mapping = source.agency_mode_mapping or {}
        route_dicts = []
        for route in routes_raw:
            mode = None
            if route.agency_id and route.agency_id in agency_mode_mapping:
                mode = agency_mode_mapping[route.agency_id]
            else:
                mode = route_type_mapping.get(str(route.route_type))
                
            if mode is None:
                continue
            route_dicts.append(
                {
                    "route_id": route.route_id,
                    "region_id": region_id,
                    "line_code": normalizer._extract_line_code(route),
                    "route_long_name": route.route_long_name,
                    "route_color": route.route_color,
                    "route_type": route.route_type,
                    "mode": mode,
                    "source_id": source.id,
                    "is_active": True,
                }
            )

        # Convert normalized shapes to dicts with WKT geometry
        shape_dicts = []
        for s in normalized_shapes:
            shape_dicts.append(
                {
                    "shape_id": s.shape_id,
                    "region_id": region_id,
                    "route_id": s.route_id,
                    "line_code": s.line_code,
                    "mode": s.mode,
                    "source_id": source.id,
                    "geom": from_shape(s.geom, srid=4326),
                    "is_active": True,
                }
            )

        # Convert normalized stops to dicts with WKT geometry
        stop_dicts = []
        for st in normalized_stops:
            stop_dicts.append(
                {
                    "stop_id": st.stop_id,
                    "region_id": region_id,
                    "stop_name": st.stop_name,
                    "geom": from_shape(st.geom, srid=4326),
                    "location_type": st.location_type,
                    "source_id": source.id,
                    "is_active": True,
                }
            )

        # Convert route_stops to dicts
        route_stop_dicts = []
        for rs in normalized_route_stops:
            route_stop_dicts.append(
                {
                    "route_id": rs.route_id,
                    "stop_id": rs.stop_id,
                    "line_code": rs.line_code,
                    "mode": rs.mode,
                    "region_id": region_id,
                    "stop_sequence": rs.stop_sequence,
                    "source_id": source.id,
                    "is_active": True,
                }
            )

        # Convert connections to dicts
        connection_dicts = []
        for c in normalized_connections:
            connection_dicts.append(
                {
                    "from_stop_id": c.from_stop_id,
                    "to_stop_id": c.to_stop_id,
                    "route_id": c.route_id,
                    "shape_id": c.shape_id,
                    "mode": c.mode,
                    "region_id": region_id,
                    "sequence_order": c.sequence_order,
                    "distance_meters": c.distance_meters,
                    "source_id": source.id,
                    "is_active": True,
                }
            )

        # Convert calendars to dicts
        calendar_dicts = []
        for cal in normalized_calendars:
            calendar_dicts.append(
                {
                    "service_id": cal.service_id,
                    "region_id": region_id,
                    "monday": cal.monday,
                    "tuesday": cal.tuesday,
                    "wednesday": cal.wednesday,
                    "thursday": cal.thursday,
                    "friday": cal.friday,
                    "saturday": cal.saturday,
                    "sunday": cal.sunday,
                    "start_date": cal.start_date,
                    "end_date": cal.end_date,
                    "source_id": source.id,
                    "is_active": True,
                }
            )

        # Convert calendar_dates to dicts
        calendar_date_dicts = []
        for cd in normalized_calendar_dates:
            calendar_date_dicts.append(
                {
                    "service_id": cd.service_id,
                    "date": cd.date,
                    "region_id": region_id,
                    "exception_type": cd.exception_type,
                    "source_id": source.id,
                    "is_active": True,
                }
            )

        # Convert frequencies to dicts
        frequency_dicts = []
        for freq in normalized_frequencies:
            frequency_dicts.append(
                {
                    "trip_id": freq.trip_id,
                    "start_time": freq.start_time,
                    "region_id": region_id,
                    "end_time": freq.end_time,
                    "headway_secs": freq.headway_secs,
                    "exact_times": freq.exact_times,
                    "source_id": source.id,
                    "is_active": True,
                }
            )

        return {
            "shapes": shape_dicts,
            "stops": stop_dicts,
            "routes": route_dicts,
            "route_stops": route_stop_dicts,
            "connections": connection_dicts,
            "calendars": calendar_dicts,
            "calendar_dates": calendar_date_dicts,
            "frequencies": frequency_dicts,
            # Keep normalized objects for Redis publishing
            "_normalized_shapes": normalized_shapes,
            "_normalized_stops": normalized_stops,
            "_normalized_route_stops": normalized_route_stops,
        }

    async def _load(
        self,
        data: dict[str, list],
        region_id: str,
        source: GtfsSourceConfig,
        cycle_start: datetime,
    ) -> None:
        """Persist data to PostGIS, soft-delete stale records, publish to Redis.

        Args:
            data: Dictionary of entity dicts ready for upsert.
            region_id: The region identifier.
            source: The GTFS source configuration.
            cycle_start: Timestamp marking the start of this ETL cycle.
        """
        async with AsyncSessionLocal() as session:
            repo = TopologyRepository(session)

            # Upsert all entities
            await repo.upsert_routes(data["routes"], region_id)
            await repo.upsert_shapes(data["shapes"], region_id)
            await repo.upsert_stops(data["stops"], region_id)
            await repo.upsert_connections(data["connections"], region_id)
            await repo.upsert_route_stops(data["route_stops"], region_id)
            await repo.upsert_calendar(data["calendars"], region_id)
            await repo.upsert_calendar_dates(data["calendar_dates"], region_id)
            await repo.upsert_frequencies(data["frequencies"], region_id)

            # Soft-delete stale records (not updated in this cycle)
            stale_counts = await repo.soft_delete_stale(
                region_id, source.id, cycle_start
            )

            # Get Redis keys to remove (from deactivated records)
            inactive_keys = await repo.get_inactive_keys(
                region_id, source.id, cycle_start
            )

            await session.commit()

        logger.info(
            "PostGIS upsert and soft-delete complete",
            extra={
                "region_id": region_id,
                "source_id": source.id,
                "stale_counts": stale_counts,
                "inactive_redis_keys": len(inactive_keys),
            },
        )

        # ─── Redis operations ────────────────────────────────────────
        redis_conn = redis_client.instance
        publisher = RedisPublisher(redis_conn)

        # Remove stale Redis keys
        for key in inactive_keys:
            await publisher.remove_key(key)

        # ─── Publish new shapes to Redis ─────────────────────────────
        normalized_shapes = data.get("_normalized_shapes", [])
        
        # 1. Agrupa todas as shapes da região por (mode, line_code)
        shapes_by_route: dict[tuple[str, str], list] = {}
        for shape in normalized_shapes:
            key = (shape.mode, shape.line_code)
            shapes_by_route.setdefault(key, []).append(shape)

        # 2. Publica uma FeatureCollection para cada linha (agrupando ida, volta e variantes)
        for (mode, line_code), shapes in shapes_by_route.items():
            features = []
            for s in shapes:
                features.append({
                    "type": "Feature",
                    "geometry": mapping(s.geom),
                    "properties": {
                        "shape_id": s.shape_id,
                        "route_id": s.route_id,
                        "line_code": s.line_code,
                        "mode": s.mode,
                    },
                })
            
            if features:
                feature_collection = {
                    "type": "FeatureCollection",
                    "features": features,
                }
                # Esta função agora enviará uma coleção, garantindo que ida/volta cheguem juntas
                await publisher.publish_shape(
                    region_id, mode, line_code, feature_collection
                )

        # Publish stops grouped by route (line_code + mode)
        normalized_route_stops = data.get("_normalized_route_stops", [])
        normalized_stops = data.get("_normalized_stops", [])

        # Build stop lookup for geometry
        stops_by_id = {s.stop_id: s for s in normalized_stops}

        # Group route_stops by (mode, line_code)
        stops_by_route: dict[tuple[str, str], list] = {}
        for rs in normalized_route_stops:
            key = (rs.mode, rs.line_code)
            stops_by_route.setdefault(key, []).append(rs)

        for (mode, line_code), route_stops in stops_by_route.items():
            features = []
            for rs in route_stops:
                stop = stops_by_id.get(rs.stop_id)
                if stop is None:
                    continue
                features.append(
                    {
                        "type": "Feature",
                        "geometry": mapping(stop.geom),
                        "properties": {
                            "stop_id": stop.stop_id,
                            "stop_name": stop.stop_name,
                            "stop_sequence": rs.stop_sequence,
                        },
                    }
                )

            if features:
                feature_collection = {
                    "type": "FeatureCollection",
                    "features": features,
                }
                await publisher.publish_stops(
                    region_id, mode, line_code, feature_collection
                )

        logger.info(
            "Redis publish complete",
            extra={
                "region_id": region_id,
                "source_id": source.id,
                "shapes_published": len(normalized_shapes),
                "stop_routes_published": len(stops_by_route),
                "keys_removed": len(inactive_keys),
            },
        )

    async def _save_state(
        self,
        region_id: str,
        source: GtfsSourceConfig,
        cycle_start: datetime,
        result: EtlResult,
    ) -> None:
        """Save successful ETL state to the database."""
        async with AsyncSessionLocal() as session:
            state_repo = EtlStateRepository(session)
            await state_repo.save_state(
                region_id=region_id,
                source_id=source.id,
                modified=self._modified_remote,
                stats={
                    "total_shapes": result.total_shapes,
                    "total_stops": result.total_stops,
                    "total_routes": result.total_routes,
                    "errors": result.errors if result.errors else None,
                },
            )
            await session.commit()

    async def _save_state_with_error(
        self,
        region_id: str,
        source: GtfsSourceConfig,
        cycle_start: datetime,
        result: EtlResult,
    ) -> None:
        """Save ETL state with error information."""
        try:
            async with AsyncSessionLocal() as session:
                state_repo = EtlStateRepository(session)
                await state_repo.save_state(
                    region_id=region_id,
                    source_id=source.id,
                    modified=self._modified_remote,
                    stats={
                        "total_shapes": result.total_shapes,
                        "total_stops": result.total_stops,
                        "total_routes": result.total_routes,
                        "errors": result.errors,
                    },
                )
                await session.commit()
        except Exception as e:
            logger.error(
                "Failed to save ETL error state",
                extra={
                    "region_id": region_id,
                    "source_id": source.id,
                    "error": str(e),
                },
            )
