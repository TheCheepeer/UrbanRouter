"""Normalizer — transforms parsed GTFS domain objects into topology models.

Groups raw GTFS records, constructs geometries, resolves relationships
(shape → route via trips), and assigns transport mode from config mapping.
"""

import datetime as dt
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

from pyproj import Geod
from shapely.geometry import LineString, Point

from app.schemas.config import GtfsSourceConfig
from app.schemas.gtfs import (
    GtfsCalendar,
    GtfsCalendarDate,
    GtfsFrequency,
    GtfsRoute,
    GtfsShape,
    GtfsStop,
    GtfsStopTime,
    GtfsTrip,
)

logger = logging.getLogger(__name__)


@dataclass
class NormalizedShape:
    """A fully resolved shape ready for persistence."""

    shape_id: str
    route_id: str
    line_code: str
    mode: str
    geom: LineString


@dataclass
class NormalizedStop:
    """A stop with Point geometry ready for persistence."""

    stop_id: str
    stop_name: str
    geom: Point
    location_type: int


@dataclass
class NormalizedRouteStop:
    """Association between a stop and a route with sequence and mode info."""

    route_id: str
    stop_id: str
    line_code: str
    mode: str
    stop_sequence: int


@dataclass
class NormalizedConnection:
    """A connection between two consecutive stops on a route."""

    from_stop_id: str
    to_stop_id: str
    route_id: str
    shape_id: str
    mode: str
    region_id: str
    sequence_order: int
    distance_meters: float


@dataclass
class NormalizedCalendar:
    """A calendar entry ready for persistence."""

    service_id: str
    monday: bool
    tuesday: bool
    wednesday: bool
    thursday: bool
    friday: bool
    saturday: bool
    sunday: bool
    start_date: dt.date
    end_date: dt.date


@dataclass
class NormalizedCalendarDate:
    """A calendar date exception ready for persistence."""

    service_id: str
    date: dt.date
    exception_type: int


@dataclass
class NormalizedFrequency:
    """A frequency entry ready for persistence."""

    trip_id: str
    start_time: str
    end_time: str
    headway_secs: int
    exact_times: int


@dataclass
class NormalizerResult:
    """Container for all normalized topology data produced by the Normalizer."""

    shapes: list[NormalizedShape] = field(default_factory=list)
    stops: list[NormalizedStop] = field(default_factory=list)
    route_stops: list[NormalizedRouteStop] = field(default_factory=list)
    connections: list[NormalizedConnection] = field(default_factory=list)
    calendars: list[NormalizedCalendar] = field(default_factory=list)
    calendar_dates: list[NormalizedCalendarDate] = field(default_factory=list)
    frequencies: list[NormalizedFrequency] = field(default_factory=list)


class Normalizer:
    """Normalizes parsed GTFS data into topology models.

    This class is extended incrementally — build_shapes is the first method,
    with build_stops, build_connections, etc. added in subsequent tasks.
    """

    def __init__(
        self,
        source_config: GtfsSourceConfig,
        region_id: str,
        source_id: str,
    ) -> None:
        self._source_config = source_config
        self._region_id = region_id
        self._source_id = source_id

    def _extract_line_code(self, route: GtfsRoute) -> str:
        """Extrai o line_code baseado na configuração do providers.json.
        
        Se line_code_extractor estiver configurado, tenta aplicar a regex
        no campo especificado. Se encontrar match com um grupo, retorna ele.
        Caso contrário (ou se não houver configuração), usa route_short_name.
        """
        default_line_code = route.route_short_name
        extractor = self._source_config.line_code_extractor

        if not extractor:
            return default_line_code

        if extractor.condition_field and extractor.condition_regex:
            condition_value = getattr(route, extractor.condition_field, None)
            if not condition_value:
                return default_line_code
            try:
                if not re.search(extractor.condition_regex, str(condition_value)):
                    return default_line_code
            except re.error as e:
                logger.error(
                    "Regex error in line_code_extractor condition",
                    extra={"regex": extractor.condition_regex, "error": str(e)},
                )
                return default_line_code

        target_value = getattr(route, extractor.target_field, None)
        if not target_value:
            return default_line_code

        try:
            match = re.search(extractor.regex, str(target_value))
            if match and match.groups():
                return match.group(1)
        except re.error as e:
            logger.error(
                "Regex error in line_code_extractor",
                extra={"regex": extractor.regex, "error": str(e)},
            )

        return default_line_code

    def build_shapes(
        self,
        shapes: list[GtfsShape],
        trips: list[GtfsTrip],
        routes: list[GtfsRoute],
    ) -> list[NormalizedShape]:
        """Build normalized shapes from GTFS data.

        Groups shape points by shape_id, sorts by shape_pt_sequence,
        constructs LineString geometries, and resolves route association
        via trips (shape_id → trip → route_id).

        Args:
            shapes: Parsed GtfsShape records from shapes.txt.
            trips: Parsed GtfsTrip records from trips.txt.
            routes: Parsed GtfsRoute records from routes.txt.

        Returns:
            List of NormalizedShape objects ready for persistence.
        """
        route_type_mapping = self._source_config.route_type_mapping

        # Build lookup: route_id → GtfsRoute
        routes_by_id: dict[str, GtfsRoute] = {r.route_id: r for r in routes}

        # Build lookup: shape_id → route_id (via trips)
        shape_to_route: dict[str, str] = {}
        for trip in trips:
            if trip.shape_id and trip.shape_id not in shape_to_route:
                shape_to_route[trip.shape_id] = trip.route_id

        # Group shape points by shape_id
        points_by_shape: dict[str, list[GtfsShape]] = {}
        for point in shapes:
            points_by_shape.setdefault(point.shape_id, []).append(point)

        result: list[NormalizedShape] = []

        for shape_id, points in points_by_shape.items():
            # Resolve route for this shape
            route_id = shape_to_route.get(shape_id)
            if route_id is None:
                logger.warning(
                    "Shape has no associated route via trips, skipping",
                    extra={"shape_id": shape_id},
                )
                continue

            route = routes_by_id.get(route_id)
            if route is None:
                logger.warning(
                    "Route referenced by trip not found in routes.txt, skipping shape",
                    extra={"shape_id": shape_id, "route_id": route_id},
                )
                continue

            # Resolve mode from agency_id first, then route_type_mapping
            mode = None
            if self._source_config.agency_mode_mapping and route.agency_id:
                mode = self._source_config.agency_mode_mapping.get(route.agency_id)
            
            if mode is None:
                route_type_key = str(route.route_type)
                mode = route_type_mapping.get(route_type_key)

            if mode is None:
                logger.warning(
                    "route_type not in route_type_mapping, discarding shape",
                    extra={
                        "shape_id": shape_id,
                        "route_id": route_id,
                        "route_type": route.route_type,
                    },
                )
                continue

            # Sort points by shape_pt_sequence and build LineString
            sorted_points = sorted(points, key=lambda p: p.shape_pt_sequence)

            # Need at least 2 points for a valid LineString
            if len(sorted_points) < 2:
                logger.warning(
                    "Shape has fewer than 2 points, skipping",
                    extra={"shape_id": shape_id, "num_points": len(sorted_points)},
                )
                continue

            coords = [
                (pt.shape_pt_lon, pt.shape_pt_lat) for pt in sorted_points
            ]
            geom = LineString(coords)

            line_code = self._extract_line_code(route)

            result.append(
                NormalizedShape(
                    shape_id=shape_id,
                    route_id=route_id,
                    line_code=line_code,
                    mode=mode,
                    geom=geom,
                )
            )

        logger.info(
            "Shapes normalization complete",
            extra={
                "region_id": self._region_id,
                "source_id": self._source_id,
                "total_shape_ids": len(points_by_shape),
                "normalized_shapes": len(result),
            },
        )

        return result

    def build_stops(self, stops: list[GtfsStop]) -> list[NormalizedStop]:
        """Build normalized stops with Point geometries from GTFS data.

        Constructs Shapely Point geometries (lon, lat order) for each stop.

        Args:
            stops: Parsed GtfsStop records from stops.txt.

        Returns:
            List of NormalizedStop objects ready for persistence.
        """
        result: list[NormalizedStop] = []

        for stop in stops:
            # Validate coordinates are within valid WGS84 range
            if not (-90 <= stop.stop_lat <= 90 and -180 <= stop.stop_lon <= 180):
                logger.warning(
                    "Stop has invalid coordinates, skipping",
                    extra={
                        "stop_id": stop.stop_id,
                        "stop_lat": stop.stop_lat,
                        "stop_lon": stop.stop_lon,
                    },
                )
                continue

            # Point geometry uses (lon, lat) order
            geom = Point(stop.stop_lon, stop.stop_lat)

            result.append(
                NormalizedStop(
                    stop_id=stop.stop_id,
                    stop_name=stop.stop_name,
                    geom=geom,
                    location_type=stop.location_type,
                )
            )

        logger.info(
            "Stops normalization complete",
            extra={
                "region_id": self._region_id,
                "source_id": self._source_id,
                "total_stops_input": len(stops),
                "normalized_stops": len(result),
            },
        )

        return result

    def build_route_stops(
        self,
        stop_times: list[GtfsStopTime],
        trips: list[GtfsTrip],
        routes: list[GtfsRoute],
    ) -> list[NormalizedRouteStop]:
        """Build route-stop associations from stop_times.txt.

        Associates stops to routes via trips (stop_time → trip → route),
        deriving line_code and mode from the route. For each route-stop pair,
        keeps the minimum stop_sequence observed across all trips of that route.

        Args:
            stop_times: Parsed GtfsStopTime records from stop_times.txt.
            trips: Parsed GtfsTrip records from trips.txt.
            routes: Parsed GtfsRoute records from routes.txt.

        Returns:
            List of NormalizedRouteStop objects ready for persistence.
        """
        route_type_mapping = self._source_config.route_type_mapping

        # Build lookup: route_id → GtfsRoute
        routes_by_id: dict[str, GtfsRoute] = {r.route_id: r for r in routes}

        # Build lookup: trip_id → route_id
        trip_to_route: dict[str, str] = {t.trip_id: t.route_id for t in trips}

        # Collect unique (route_id, stop_id) pairs with minimum stop_sequence
        # Key: (route_id, stop_id) → min stop_sequence
        route_stop_sequences: dict[tuple[str, str], int] = {}

        for st in stop_times:
            route_id = trip_to_route.get(st.trip_id)
            if route_id is None:
                continue

            key = (route_id, st.stop_id)
            existing_seq = route_stop_sequences.get(key)
            if existing_seq is None or st.stop_sequence < existing_seq:
                route_stop_sequences[key] = st.stop_sequence

        result: list[NormalizedRouteStop] = []

        for (route_id, stop_id), stop_sequence in route_stop_sequences.items():
            route = routes_by_id.get(route_id)
            if route is None:
                logger.warning(
                    "Route referenced by trip not found in routes.txt, skipping route-stop",
                    extra={"route_id": route_id, "stop_id": stop_id},
                )
                continue

            # Resolve mode from agency_id first, then route_type_mapping
            mode = None
            if self._source_config.agency_mode_mapping and route.agency_id:
                mode = self._source_config.agency_mode_mapping.get(route.agency_id)

            if mode is None:
                route_type_key = str(route.route_type)
                mode = route_type_mapping.get(route_type_key)

            if mode is None:
                # Route type not mapped — skip this route-stop association
                continue

            line_code = self._extract_line_code(route)

            result.append(
                NormalizedRouteStop(
                    route_id=route_id,
                    stop_id=stop_id,
                    line_code=line_code,
                    mode=mode,
                    stop_sequence=stop_sequence,
                )
            )

        logger.info(
            "Route-stops normalization complete",
            extra={
                "region_id": self._region_id,
                "source_id": self._source_id,
                "total_stop_times": len(stop_times),
                "normalized_route_stops": len(result),
            },
        )

        return result

    def build_connections(
        self,
        stop_times: list[GtfsStopTime],
        trips: list[GtfsTrip],
        routes: list[GtfsRoute],
        stops: list[GtfsStop],
    ) -> list[NormalizedConnection]:
        """Build connections between consecutive stops from stop_times.

        For each trip, orders stop_times by stop_sequence and creates
        consecutive stop pairs (from_stop → to_stop). Calculates geodesic
        distance between stops using pyproj (WGS84 ellipsoid). Deduplicates
        connections by (from_stop_id, to_stop_id, route_id).

        Args:
            stop_times: Parsed GtfsStopTime records from stop_times.txt.
            trips: Parsed GtfsTrip records from trips.txt.
            routes: Parsed GtfsRoute records from routes.txt.
            stops: Parsed GtfsStop records from stops.txt (for coordinates).

        Returns:
            List of NormalizedConnection objects ready for persistence.
        """
        route_type_mapping = self._source_config.route_type_mapping

        # Build lookups
        routes_by_id: dict[str, GtfsRoute] = {r.route_id: r for r in routes}
        trip_by_id: dict[str, GtfsTrip] = {t.trip_id: t for t in trips}
        stops_by_id: dict[str, GtfsStop] = {s.stop_id: s for s in stops}

        # Group stop_times by trip_id
        stop_times_by_trip: dict[str, list[GtfsStopTime]] = {}
        for st in stop_times:
            stop_times_by_trip.setdefault(st.trip_id, []).append(st)

        # Geodesic calculator (WGS84 ellipsoid)
        geod = Geod(ellps="WGS84")

        # Deduplicate connections: key = (from_stop_id, to_stop_id, route_id)
        # Value = NormalizedConnection (keep first encountered)
        seen: dict[tuple[str, str, str], NormalizedConnection] = {}

        for trip_id, trip_stop_times in stop_times_by_trip.items():
            trip = trip_by_id.get(trip_id)
            if trip is None:
                continue

            route = routes_by_id.get(trip.route_id)
            if route is None:
                continue

            # Resolve mode from agency_id first, then route_type_mapping
            mode = None
            if self._source_config.agency_mode_mapping and route.agency_id:
                mode = self._source_config.agency_mode_mapping.get(route.agency_id)

            if mode is None:
                route_type_key = str(route.route_type)
                mode = route_type_mapping.get(route_type_key)
                
            if mode is None:
                continue

            # Sort stop_times by stop_sequence
            sorted_st = sorted(trip_stop_times, key=lambda s: s.stop_sequence)

            # Create consecutive pairs
            for i in range(len(sorted_st) - 1):
                from_st = sorted_st[i]
                to_st = sorted_st[i + 1]

                dedup_key = (from_st.stop_id, to_st.stop_id, trip.route_id)
                if dedup_key in seen:
                    continue

                from_stop = stops_by_id.get(from_st.stop_id)
                to_stop = stops_by_id.get(to_st.stop_id)

                if from_stop is None or to_stop is None:
                    logger.warning(
                        "Stop referenced in stop_times not found in stops.txt, skipping connection",
                        extra={
                            "from_stop_id": from_st.stop_id,
                            "to_stop_id": to_st.stop_id,
                            "trip_id": trip_id,
                        },
                    )
                    continue

                # Validate coordinates
                if not (
                    -90 <= from_stop.stop_lat <= 90
                    and -180 <= from_stop.stop_lon <= 180
                    and -90 <= to_stop.stop_lat <= 90
                    and -180 <= to_stop.stop_lon <= 180
                ):
                    continue

                # Calculate geodesic distance (meters)
                _, _, distance_meters = geod.inv(
                    from_stop.stop_lon,
                    from_stop.stop_lat,
                    to_stop.stop_lon,
                    to_stop.stop_lat,
                )
                distance_meters = abs(distance_meters)

                connection = NormalizedConnection(
                    from_stop_id=from_st.stop_id,
                    to_stop_id=to_st.stop_id,
                    route_id=trip.route_id,
                    shape_id=trip.shape_id,
                    mode=mode,
                    region_id=self._region_id,
                    sequence_order=i + 1,
                    distance_meters=distance_meters,
                )

                seen[dedup_key] = connection

        result = list(seen.values())

        logger.info(
            "Connections normalization complete",
            extra={
                "region_id": self._region_id,
                "source_id": self._source_id,
                "total_trips_processed": len(stop_times_by_trip),
                "normalized_connections": len(result),
            },
        )

        return result

    def build_calendar(
        self,
        calendars: list[GtfsCalendar],
    ) -> list[NormalizedCalendar]:
        """Build normalized calendar entries from GTFS calendar.txt data.

        Converts integer day-of-week fields (1/0) to booleans and parses
        date strings (YYYYMMDD) into date objects.

        Args:
            calendars: Parsed GtfsCalendar records from calendar.txt.

        Returns:
            List of NormalizedCalendar objects ready for persistence.
        """
        result: list[NormalizedCalendar] = []

        for cal in calendars:
            try:
                start_date = dt.date(
                    int(cal.start_date[:4]),
                    int(cal.start_date[4:6]),
                    int(cal.start_date[6:8]),
                )
                end_date = dt.date(
                    int(cal.end_date[:4]),
                    int(cal.end_date[4:6]),
                    int(cal.end_date[6:8]),
                )
            except (ValueError, IndexError):
                logger.warning(
                    "Calendar has invalid date format, skipping",
                    extra={
                        "service_id": cal.service_id,
                        "start_date": cal.start_date,
                        "end_date": cal.end_date,
                    },
                )
                continue

            result.append(
                NormalizedCalendar(
                    service_id=cal.service_id,
                    monday=bool(cal.monday),
                    tuesday=bool(cal.tuesday),
                    wednesday=bool(cal.wednesday),
                    thursday=bool(cal.thursday),
                    friday=bool(cal.friday),
                    saturday=bool(cal.saturday),
                    sunday=bool(cal.sunday),
                    start_date=start_date,
                    end_date=end_date,
                )
            )

        logger.info(
            "Calendar normalization complete",
            extra={
                "region_id": self._region_id,
                "source_id": self._source_id,
                "total_calendars_input": len(calendars),
                "normalized_calendars": len(result),
            },
        )

        return result

    def build_calendar_dates(
        self,
        calendar_dates: list[GtfsCalendarDate],
    ) -> list[NormalizedCalendarDate]:
        """Build normalized calendar date exceptions from GTFS calendar_dates.txt.

        Parses date strings (YYYYMMDD) into date objects and passes through
        the exception_type field.

        Args:
            calendar_dates: Parsed GtfsCalendarDate records from calendar_dates.txt.

        Returns:
            List of NormalizedCalendarDate objects ready for persistence.
        """
        result: list[NormalizedCalendarDate] = []

        for cd in calendar_dates:
            try:
                date = dt.date(
                    int(cd.date[:4]),
                    int(cd.date[4:6]),
                    int(cd.date[6:8]),
                )
            except (ValueError, IndexError):
                logger.warning(
                    "Calendar date has invalid date format, skipping",
                    extra={
                        "service_id": cd.service_id,
                        "date": cd.date,
                    },
                )
                continue

            result.append(
                NormalizedCalendarDate(
                    service_id=cd.service_id,
                    date=date,
                    exception_type=cd.exception_type,
                )
            )

        logger.info(
            "Calendar dates normalization complete",
            extra={
                "region_id": self._region_id,
                "source_id": self._source_id,
                "total_calendar_dates_input": len(calendar_dates),
                "normalized_calendar_dates": len(result),
            },
        )

        return result

    def build_frequencies(
        self,
        frequencies: list[GtfsFrequency],
    ) -> list[NormalizedFrequency]:
        """Build normalized frequency entries from GTFS frequencies.txt.

        Straightforward pass-through mapping of frequency fields.

        Args:
            frequencies: Parsed GtfsFrequency records from frequencies.txt.

        Returns:
            List of NormalizedFrequency objects ready for persistence.
        """
        result: list[NormalizedFrequency] = []

        for freq in frequencies:
            result.append(
                NormalizedFrequency(
                    trip_id=freq.trip_id,
                    start_time=freq.start_time,
                    end_time=freq.end_time,
                    headway_secs=freq.headway_secs,
                    exact_times=freq.exact_times,
                )
            )

        logger.info(
            "Frequencies normalization complete",
            extra={
                "region_id": self._region_id,
                "source_id": self._source_id,
                "total_frequencies_input": len(frequencies),
                "normalized_frequencies": len(result),
            },
        )

        return result
