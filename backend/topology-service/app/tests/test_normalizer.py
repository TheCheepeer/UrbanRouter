"""Unit tests for Normalizer — build_shapes, build_stops, build_route_stops, and build_connections methods."""

import logging

import pytest
from shapely.geometry import LineString, Point

from app.schemas.config import GtfsSourceConfig
from app.schemas.gtfs import GtfsRoute, GtfsShape, GtfsStop, GtfsStopTime, GtfsTrip
from app.services.normalizer import (
    Normalizer,
    NormalizedConnection,
    NormalizedRouteStop,
    NormalizedShape,
    NormalizedStop,
)


@pytest.fixture
def source_config() -> GtfsSourceConfig:
    """A typical source config with BUS and BRT mappings."""
    return GtfsSourceConfig(
        id="smtr-bus-brt",
        item_id="test-item-id",
        detection_url="https://example.com/items/{item_id}?f=json",
        download_url="https://example.com/items/{item_id}/data",
        route_type_mapping={"700": "BUS", "702": "BRT"},
    )


@pytest.fixture
def normalizer(source_config: GtfsSourceConfig) -> Normalizer:
    return Normalizer(
        source_config=source_config,
        region_id="br-rj-rio",
        source_id="smtr-bus-brt",
    )


def _make_shapes(shape_id: str, coords: list[tuple[float, float]]) -> list[GtfsShape]:
    """Helper to create GtfsShape points for a given shape_id."""
    return [
        GtfsShape(
            shape_id=shape_id,
            shape_pt_lat=lat,
            shape_pt_lon=lon,
            shape_pt_sequence=seq,
        )
        for seq, (lat, lon) in enumerate(coords, start=1)
    ]


class TestBuildShapesBasic:
    """Tests for basic build_shapes functionality."""

    def test_single_shape_with_route(self, normalizer: Normalizer):
        """A single shape linked to a route via a trip produces one NormalizedShape."""
        shapes = _make_shapes("S001", [(-22.9, -43.1), (-22.91, -43.11), (-22.92, -43.12)])
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="S001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]

        result = normalizer.build_shapes(shapes, trips, routes)

        assert len(result) == 1
        assert result[0].shape_id == "S001"
        assert result[0].route_id == "R001"
        assert result[0].line_code == "474"
        assert result[0].mode == "BUS"
        assert isinstance(result[0].geom, LineString)
        assert len(result[0].geom.coords) == 3

    def test_multiple_shapes_different_routes(self, normalizer: Normalizer):
        """Multiple shapes linked to different routes are all normalized."""
        shapes = (
            _make_shapes("S001", [(-22.9, -43.1), (-22.91, -43.11)])
            + _make_shapes("S002", [(-22.8, -43.0), (-22.81, -43.01)])
        )
        trips = [
            GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="S001"),
            GtfsTrip(trip_id="T002", route_id="R002", service_id="SV1", shape_id="S002"),
        ]
        routes = [
            GtfsRoute(route_id="R001", route_short_name="474", route_type=700),
            GtfsRoute(route_id="R002", route_short_name="52C", route_type=702),
        ]

        result = normalizer.build_shapes(shapes, trips, routes)

        assert len(result) == 2
        modes = {s.shape_id: s.mode for s in result}
        assert modes["S001"] == "BUS"
        assert modes["S002"] == "BRT"

    def test_empty_inputs(self, normalizer: Normalizer):
        """Empty inputs produce empty result."""
        result = normalizer.build_shapes([], [], [])
        assert result == []


class TestBuildShapesSequenceOrdering:
    """Tests that shape points are ordered by shape_pt_sequence."""

    def test_points_sorted_by_sequence(self, normalizer: Normalizer):
        """Points arrive out of order but LineString follows shape_pt_sequence."""
        shapes = [
            GtfsShape(shape_id="S001", shape_pt_lat=-22.92, shape_pt_lon=-43.12, shape_pt_sequence=3),
            GtfsShape(shape_id="S001", shape_pt_lat=-22.9, shape_pt_lon=-43.1, shape_pt_sequence=1),
            GtfsShape(shape_id="S001", shape_pt_lat=-22.91, shape_pt_lon=-43.11, shape_pt_sequence=2),
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="S001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]

        result = normalizer.build_shapes(shapes, trips, routes)

        assert len(result) == 1
        coords = list(result[0].geom.coords)
        # Coords should be in sequence order: seq 1, 2, 3
        assert coords == [(-43.1, -22.9), (-43.11, -22.91), (-43.12, -22.92)]

    def test_non_contiguous_sequences(self, normalizer: Normalizer):
        """Non-contiguous sequence numbers still produce correct ordering."""
        shapes = [
            GtfsShape(shape_id="S001", shape_pt_lat=-22.9, shape_pt_lon=-43.1, shape_pt_sequence=10),
            GtfsShape(shape_id="S001", shape_pt_lat=-22.91, shape_pt_lon=-43.11, shape_pt_sequence=5),
            GtfsShape(shape_id="S001", shape_pt_lat=-22.92, shape_pt_lon=-43.12, shape_pt_sequence=20),
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="S001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]

        result = normalizer.build_shapes(shapes, trips, routes)

        coords = list(result[0].geom.coords)
        # Sorted by sequence: 5, 10, 20
        assert coords == [(-43.11, -22.91), (-43.1, -22.9), (-43.12, -22.92)]


class TestBuildShapesRouteAssociation:
    """Tests for shape → route association via trips."""

    def test_shape_without_trip_is_skipped(self, normalizer: Normalizer, caplog):
        """A shape with no trip referencing it is skipped with a warning."""
        shapes = _make_shapes("S001", [(-22.9, -43.1), (-22.91, -43.11)])
        trips: list[GtfsTrip] = []  # No trips reference S001
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]

        with caplog.at_level(logging.WARNING):
            result = normalizer.build_shapes(shapes, trips, routes)

        assert result == []
        assert "no associated route" in caplog.text.lower()

    def test_shape_with_missing_route_is_skipped(self, normalizer: Normalizer, caplog):
        """A shape whose trip references a non-existent route is skipped."""
        shapes = _make_shapes("S001", [(-22.9, -43.1), (-22.91, -43.11)])
        trips = [GtfsTrip(trip_id="T001", route_id="R999", service_id="SV1", shape_id="S001")]
        routes: list[GtfsRoute] = []  # R999 doesn't exist

        with caplog.at_level(logging.WARNING):
            result = normalizer.build_shapes(shapes, trips, routes)

        assert result == []
        assert "not found" in caplog.text.lower()

    def test_multiple_trips_same_shape_uses_first(self, normalizer: Normalizer):
        """When multiple trips reference the same shape, the first trip's route is used."""
        shapes = _make_shapes("S001", [(-22.9, -43.1), (-22.91, -43.11)])
        trips = [
            GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="S001"),
            GtfsTrip(trip_id="T002", route_id="R002", service_id="SV1", shape_id="S001"),
        ]
        routes = [
            GtfsRoute(route_id="R001", route_short_name="474", route_type=700),
            GtfsRoute(route_id="R002", route_short_name="475", route_type=700),
        ]

        result = normalizer.build_shapes(shapes, trips, routes)

        assert len(result) == 1
        assert result[0].route_id == "R001"
        assert result[0].line_code == "474"


class TestBuildShapesModeMapping:
    """Tests for route_type → mode mapping."""

    def test_unmapped_route_type_discards_shape(self, normalizer: Normalizer, caplog):
        """A shape whose route has an unmapped route_type is discarded with a warning."""
        shapes = _make_shapes("S001", [(-22.9, -43.1), (-22.91, -43.11)])
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="S001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="VLT1", route_type=0)]  # 0 not in mapping

        with caplog.at_level(logging.WARNING):
            result = normalizer.build_shapes(shapes, trips, routes)

        assert result == []
        assert "route_type_mapping" in caplog.text.lower() or "route_type" in caplog.text.lower()

    def test_brt_mode_assigned(self, normalizer: Normalizer):
        """route_type 702 maps to BRT."""
        shapes = _make_shapes("S001", [(-22.9, -43.1), (-22.91, -43.11)])
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="S001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="52C", route_type=702)]

        result = normalizer.build_shapes(shapes, trips, routes)

        assert len(result) == 1
        assert result[0].mode == "BRT"

    def test_mixed_mapped_and_unmapped(self, normalizer: Normalizer, caplog):
        """Only shapes with mapped route_types are included in the result."""
        shapes = (
            _make_shapes("S001", [(-22.9, -43.1), (-22.91, -43.11)])
            + _make_shapes("S002", [(-22.8, -43.0), (-22.81, -43.01)])
        )
        trips = [
            GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="S001"),
            GtfsTrip(trip_id="T002", route_id="R002", service_id="SV1", shape_id="S002"),
        ]
        routes = [
            GtfsRoute(route_id="R001", route_short_name="474", route_type=700),  # mapped
            GtfsRoute(route_id="R002", route_short_name="VLT1", route_type=0),  # unmapped
        ]

        with caplog.at_level(logging.WARNING):
            result = normalizer.build_shapes(shapes, trips, routes)

        assert len(result) == 1
        assert result[0].shape_id == "S001"
        assert result[0].mode == "BUS"


class TestBuildShapesLineCode:
    """Tests for line_code assignment."""

    def test_line_code_is_route_short_name(self, normalizer: Normalizer):
        """line_code is set to route_short_name from the associated route."""
        shapes = _make_shapes("S001", [(-22.9, -43.1), (-22.91, -43.11)])
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="S001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="BRT52C", route_type=702)]

        result = normalizer.build_shapes(shapes, trips, routes)

        assert result[0].line_code == "BRT52C"


class TestBuildShapesGeometry:
    """Tests for geometry construction."""

    def test_linestring_coordinates_are_lon_lat(self, normalizer: Normalizer):
        """LineString uses (lon, lat) coordinate order as per WGS84/GeoJSON convention."""
        shapes = _make_shapes("S001", [(-22.9, -43.1), (-22.91, -43.11)])
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="S001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]

        result = normalizer.build_shapes(shapes, trips, routes)

        coords = list(result[0].geom.coords)
        # shape_pt_lon is x (first), shape_pt_lat is y (second)
        assert coords[0] == (-43.1, -22.9)
        assert coords[1] == (-43.11, -22.91)

    def test_shape_with_single_point_is_skipped(self, normalizer: Normalizer, caplog):
        """A shape with only 1 point cannot form a LineString and is skipped."""
        shapes = [
            GtfsShape(shape_id="S001", shape_pt_lat=-22.9, shape_pt_lon=-43.1, shape_pt_sequence=1)
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="S001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]

        with caplog.at_level(logging.WARNING):
            result = normalizer.build_shapes(shapes, trips, routes)

        assert result == []
        assert "fewer than 2" in caplog.text.lower()

    def test_shape_with_exactly_two_points(self, normalizer: Normalizer):
        """A shape with exactly 2 points produces a valid LineString."""
        shapes = _make_shapes("S001", [(-22.9, -43.1), (-22.91, -43.11)])
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="S001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]

        result = normalizer.build_shapes(shapes, trips, routes)

        assert len(result) == 1
        assert result[0].geom.is_valid
        assert len(result[0].geom.coords) == 2


# ============================================================
# Tests for build_stops
# ============================================================


class TestBuildStopsBasic:
    """Tests for basic build_stops functionality."""

    def test_single_stop(self, normalizer: Normalizer):
        """A single valid stop produces one NormalizedStop with Point geometry."""
        stops = [
            GtfsStop(stop_id="ST001", stop_name="Central", stop_lat=-22.9, stop_lon=-43.1)
        ]

        result = normalizer.build_stops(stops)

        assert len(result) == 1
        assert result[0].stop_id == "ST001"
        assert result[0].stop_name == "Central"
        assert isinstance(result[0].geom, Point)
        # Point uses (lon, lat) order
        assert result[0].geom.x == -43.1
        assert result[0].geom.y == -22.9
        assert result[0].location_type == 0

    def test_multiple_stops(self, normalizer: Normalizer):
        """Multiple stops are all normalized."""
        stops = [
            GtfsStop(stop_id="ST001", stop_name="Central", stop_lat=-22.9, stop_lon=-43.1),
            GtfsStop(stop_id="ST002", stop_name="Botafogo", stop_lat=-22.95, stop_lon=-43.18),
            GtfsStop(stop_id="ST003", stop_name="Copacabana", stop_lat=-22.97, stop_lon=-43.19),
        ]

        result = normalizer.build_stops(stops)

        assert len(result) == 3
        ids = {s.stop_id for s in result}
        assert ids == {"ST001", "ST002", "ST003"}

    def test_empty_stops(self, normalizer: Normalizer):
        """Empty input produces empty result."""
        result = normalizer.build_stops([])
        assert result == []

    def test_station_location_type(self, normalizer: Normalizer):
        """A stop with location_type=1 (station) preserves the value."""
        stops = [
            GtfsStop(
                stop_id="ST001",
                stop_name="Estação Central",
                stop_lat=-22.9,
                stop_lon=-43.1,
                location_type=1,
            )
        ]

        result = normalizer.build_stops(stops)

        assert len(result) == 1
        assert result[0].location_type == 1


class TestBuildStopsGeometry:
    """Tests for Point geometry construction in build_stops."""

    def test_point_uses_lon_lat_order(self, normalizer: Normalizer):
        """Point geometry uses (lon, lat) order as per WGS84/GeoJSON convention."""
        stops = [
            GtfsStop(stop_id="ST001", stop_name="Test", stop_lat=-22.9, stop_lon=-43.1)
        ]

        result = normalizer.build_stops(stops)

        # x = longitude, y = latitude
        assert result[0].geom.x == -43.1
        assert result[0].geom.y == -22.9

    def test_invalid_latitude_skipped(self, normalizer: Normalizer, caplog):
        """A stop with latitude outside [-90, 90] is skipped."""
        stops = [
            GtfsStop(stop_id="ST001", stop_name="Invalid", stop_lat=91.0, stop_lon=-43.1)
        ]

        with caplog.at_level(logging.WARNING):
            result = normalizer.build_stops(stops)

        assert result == []
        assert "invalid coordinates" in caplog.text.lower()

    def test_invalid_longitude_skipped(self, normalizer: Normalizer, caplog):
        """A stop with longitude outside [-180, 180] is skipped."""
        stops = [
            GtfsStop(stop_id="ST001", stop_name="Invalid", stop_lat=-22.9, stop_lon=181.0)
        ]

        with caplog.at_level(logging.WARNING):
            result = normalizer.build_stops(stops)

        assert result == []
        assert "invalid coordinates" in caplog.text.lower()

    def test_boundary_coordinates_accepted(self, normalizer: Normalizer):
        """Stops at coordinate boundaries (±90 lat, ±180 lon) are accepted."""
        stops = [
            GtfsStop(stop_id="ST001", stop_name="North Pole", stop_lat=90.0, stop_lon=0.0),
            GtfsStop(stop_id="ST002", stop_name="South Pole", stop_lat=-90.0, stop_lon=0.0),
            GtfsStop(stop_id="ST003", stop_name="Date Line", stop_lat=0.0, stop_lon=180.0),
            GtfsStop(stop_id="ST004", stop_name="Date Line W", stop_lat=0.0, stop_lon=-180.0),
        ]

        result = normalizer.build_stops(stops)

        assert len(result) == 4

    def test_mixed_valid_and_invalid_stops(self, normalizer: Normalizer):
        """Invalid stops are skipped without affecting valid ones."""
        stops = [
            GtfsStop(stop_id="ST001", stop_name="Valid", stop_lat=-22.9, stop_lon=-43.1),
            GtfsStop(stop_id="ST002", stop_name="Invalid", stop_lat=100.0, stop_lon=-43.1),
            GtfsStop(stop_id="ST003", stop_name="Also Valid", stop_lat=-22.95, stop_lon=-43.18),
        ]

        result = normalizer.build_stops(stops)

        assert len(result) == 2
        ids = {s.stop_id for s in result}
        assert ids == {"ST001", "ST003"}


# ============================================================
# Tests for build_route_stops
# ============================================================


class TestBuildRouteStopsBasic:
    """Tests for basic build_route_stops functionality."""

    def test_single_route_single_stop(self, normalizer: Normalizer):
        """A single stop_time entry produces one NormalizedRouteStop."""
        stop_times = [
            GtfsStopTime(
                trip_id="T001",
                arrival_time="08:00:00",
                departure_time="08:01:00",
                stop_id="ST001",
                stop_sequence=1,
            )
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1")]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]

        result = normalizer.build_route_stops(stop_times, trips, routes)

        assert len(result) == 1
        assert result[0].route_id == "R001"
        assert result[0].stop_id == "ST001"
        assert result[0].line_code == "474"
        assert result[0].mode == "BUS"
        assert result[0].stop_sequence == 1

    def test_multiple_stops_on_route(self, normalizer: Normalizer):
        """Multiple stops on the same route produce multiple NormalizedRouteStop entries."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T001", arrival_time="08:05:00", departure_time="08:06:00", stop_id="ST002", stop_sequence=2),
            GtfsStopTime(trip_id="T001", arrival_time="08:10:00", departure_time="08:11:00", stop_id="ST003", stop_sequence=3),
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1")]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]

        result = normalizer.build_route_stops(stop_times, trips, routes)

        assert len(result) == 3
        sequences = {rs.stop_id: rs.stop_sequence for rs in result}
        assert sequences == {"ST001": 1, "ST002": 2, "ST003": 3}

    def test_empty_inputs(self, normalizer: Normalizer):
        """Empty inputs produce empty result."""
        result = normalizer.build_route_stops([], [], [])
        assert result == []

    def test_multiple_routes(self, normalizer: Normalizer):
        """Stops from different routes are correctly associated."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T002", arrival_time="09:00:00", departure_time="09:01:00", stop_id="ST002", stop_sequence=1),
        ]
        trips = [
            GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1"),
            GtfsTrip(trip_id="T002", route_id="R002", service_id="SV1"),
        ]
        routes = [
            GtfsRoute(route_id="R001", route_short_name="474", route_type=700),
            GtfsRoute(route_id="R002", route_short_name="52C", route_type=702),
        ]

        result = normalizer.build_route_stops(stop_times, trips, routes)

        assert len(result) == 2
        route_modes = {rs.route_id: rs.mode for rs in result}
        assert route_modes["R001"] == "BUS"
        assert route_modes["R002"] == "BRT"


class TestBuildRouteStopsDeduplication:
    """Tests for deduplication of route-stop pairs across trips."""

    def test_same_stop_multiple_trips_same_route_deduplicates(self, normalizer: Normalizer):
        """The same stop served by multiple trips of the same route produces one entry."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T002", arrival_time="09:00:00", departure_time="09:01:00", stop_id="ST001", stop_sequence=1),
        ]
        trips = [
            GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1"),
            GtfsTrip(trip_id="T002", route_id="R001", service_id="SV1"),
        ]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]

        result = normalizer.build_route_stops(stop_times, trips, routes)

        assert len(result) == 1
        assert result[0].stop_id == "ST001"
        assert result[0].route_id == "R001"

    def test_keeps_minimum_stop_sequence(self, normalizer: Normalizer):
        """When the same route-stop pair appears with different sequences, keeps the minimum."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=5),
            GtfsStopTime(trip_id="T002", arrival_time="09:00:00", departure_time="09:01:00", stop_id="ST001", stop_sequence=3),
            GtfsStopTime(trip_id="T003", arrival_time="10:00:00", departure_time="10:01:00", stop_id="ST001", stop_sequence=7),
        ]
        trips = [
            GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1"),
            GtfsTrip(trip_id="T002", route_id="R001", service_id="SV1"),
            GtfsTrip(trip_id="T003", route_id="R001", service_id="SV1"),
        ]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]

        result = normalizer.build_route_stops(stop_times, trips, routes)

        assert len(result) == 1
        assert result[0].stop_sequence == 3

    def test_same_stop_different_routes_not_deduplicated(self, normalizer: Normalizer):
        """The same stop on different routes produces separate entries."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T002", arrival_time="09:00:00", departure_time="09:01:00", stop_id="ST001", stop_sequence=3),
        ]
        trips = [
            GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1"),
            GtfsTrip(trip_id="T002", route_id="R002", service_id="SV1"),
        ]
        routes = [
            GtfsRoute(route_id="R001", route_short_name="474", route_type=700),
            GtfsRoute(route_id="R002", route_short_name="52C", route_type=702),
        ]

        result = normalizer.build_route_stops(stop_times, trips, routes)

        assert len(result) == 2


class TestBuildRouteStopsModeMapping:
    """Tests for mode mapping in build_route_stops."""

    def test_unmapped_route_type_skipped(self, normalizer: Normalizer):
        """Route-stops with unmapped route_type are silently skipped."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1")]
        routes = [GtfsRoute(route_id="R001", route_short_name="VLT1", route_type=0)]  # 0 not in mapping

        result = normalizer.build_route_stops(stop_times, trips, routes)

        assert result == []

    def test_mixed_mapped_and_unmapped_routes(self, normalizer: Normalizer):
        """Only route-stops with mapped route_types are included."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T002", arrival_time="09:00:00", departure_time="09:01:00", stop_id="ST002", stop_sequence=1),
        ]
        trips = [
            GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1"),
            GtfsTrip(trip_id="T002", route_id="R002", service_id="SV1"),
        ]
        routes = [
            GtfsRoute(route_id="R001", route_short_name="474", route_type=700),  # mapped
            GtfsRoute(route_id="R002", route_short_name="VLT1", route_type=0),  # unmapped
        ]

        result = normalizer.build_route_stops(stop_times, trips, routes)

        assert len(result) == 1
        assert result[0].route_id == "R001"
        assert result[0].mode == "BUS"


class TestBuildRouteStopsEdgeCases:
    """Tests for edge cases in build_route_stops."""

    def test_stop_time_with_unknown_trip_skipped(self, normalizer: Normalizer):
        """Stop times referencing unknown trips are silently skipped."""
        stop_times = [
            GtfsStopTime(trip_id="T999", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
        ]
        trips: list[GtfsTrip] = []  # No trips
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]

        result = normalizer.build_route_stops(stop_times, trips, routes)

        assert result == []

    def test_trip_with_missing_route_skipped(self, normalizer: Normalizer, caplog):
        """Route-stops where the route doesn't exist are skipped with a warning."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R999", service_id="SV1")]
        routes: list[GtfsRoute] = []  # R999 doesn't exist

        with caplog.at_level(logging.WARNING):
            result = normalizer.build_route_stops(stop_times, trips, routes)

        assert result == []
        assert "not found" in caplog.text.lower()

    def test_line_code_from_route_short_name(self, normalizer: Normalizer):
        """line_code is derived from route_short_name."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1")]
        routes = [GtfsRoute(route_id="R001", route_short_name="BRT52C", route_type=702)]

        result = normalizer.build_route_stops(stop_times, trips, routes)

        assert result[0].line_code == "BRT52C"


# ============================================================
# Tests for build_connections
# ============================================================


def _make_stops_for_connections() -> list[GtfsStop]:
    """Helper to create stops with known coordinates for connection tests."""
    return [
        GtfsStop(stop_id="ST001", stop_name="Central", stop_lat=-22.9, stop_lon=-43.1),
        GtfsStop(stop_id="ST002", stop_name="Botafogo", stop_lat=-22.95, stop_lon=-43.18),
        GtfsStop(stop_id="ST003", stop_name="Copacabana", stop_lat=-22.97, stop_lon=-43.19),
        GtfsStop(stop_id="ST004", stop_name="Ipanema", stop_lat=-22.98, stop_lon=-43.20),
    ]


class TestBuildConnectionsBasic:
    """Tests for basic build_connections functionality."""

    def test_single_trip_creates_consecutive_pairs(self, normalizer: Normalizer):
        """A trip with 3 stops creates 2 connections (ST001→ST002, ST002→ST003)."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T001", arrival_time="08:05:00", departure_time="08:06:00", stop_id="ST002", stop_sequence=2),
            GtfsStopTime(trip_id="T001", arrival_time="08:10:00", departure_time="08:11:00", stop_id="ST003", stop_sequence=3),
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="SH001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]
        stops = _make_stops_for_connections()

        result = normalizer.build_connections(stop_times, trips, routes, stops)

        assert len(result) == 2
        pairs = [(c.from_stop_id, c.to_stop_id) for c in result]
        assert ("ST001", "ST002") in pairs
        assert ("ST002", "ST003") in pairs

    def test_single_trip_two_stops_creates_one_connection(self, normalizer: Normalizer):
        """A trip with 2 stops creates exactly 1 connection."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T001", arrival_time="08:05:00", departure_time="08:06:00", stop_id="ST002", stop_sequence=2),
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="SH001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]
        stops = _make_stops_for_connections()

        result = normalizer.build_connections(stop_times, trips, routes, stops)

        assert len(result) == 1
        assert result[0].from_stop_id == "ST001"
        assert result[0].to_stop_id == "ST002"

    def test_empty_inputs(self, normalizer: Normalizer):
        """Empty inputs produce empty result."""
        result = normalizer.build_connections([], [], [], [])
        assert result == []

    def test_single_stop_trip_no_connections(self, normalizer: Normalizer):
        """A trip with only 1 stop produces no connections."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="SH001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]
        stops = _make_stops_for_connections()

        result = normalizer.build_connections(stop_times, trips, routes, stops)

        assert result == []


class TestBuildConnectionsFields:
    """Tests for correct field assignment in connections."""

    def test_connection_includes_route_id(self, normalizer: Normalizer):
        """Connections include the route_id from the trip's route."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T001", arrival_time="08:05:00", departure_time="08:06:00", stop_id="ST002", stop_sequence=2),
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="SH001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]
        stops = _make_stops_for_connections()

        result = normalizer.build_connections(stop_times, trips, routes, stops)

        assert result[0].route_id == "R001"

    def test_connection_includes_shape_id(self, normalizer: Normalizer):
        """Connections include the shape_id from the trip."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T001", arrival_time="08:05:00", departure_time="08:06:00", stop_id="ST002", stop_sequence=2),
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="SH001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]
        stops = _make_stops_for_connections()

        result = normalizer.build_connections(stop_times, trips, routes, stops)

        assert result[0].shape_id == "SH001"

    def test_connection_includes_mode(self, normalizer: Normalizer):
        """Connections include the mode derived from route_type_mapping."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T001", arrival_time="08:05:00", departure_time="08:06:00", stop_id="ST002", stop_sequence=2),
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="SH001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]
        stops = _make_stops_for_connections()

        result = normalizer.build_connections(stop_times, trips, routes, stops)

        assert result[0].mode == "BUS"

    def test_connection_includes_region_id(self, normalizer: Normalizer):
        """Connections include the region_id from the normalizer."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T001", arrival_time="08:05:00", departure_time="08:06:00", stop_id="ST002", stop_sequence=2),
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="SH001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]
        stops = _make_stops_for_connections()

        result = normalizer.build_connections(stop_times, trips, routes, stops)

        assert result[0].region_id == "br-rj-rio"

    def test_connection_sequence_order(self, normalizer: Normalizer):
        """sequence_order is 1-based index of the connection within the trip."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T001", arrival_time="08:05:00", departure_time="08:06:00", stop_id="ST002", stop_sequence=2),
            GtfsStopTime(trip_id="T001", arrival_time="08:10:00", departure_time="08:11:00", stop_id="ST003", stop_sequence=3),
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="SH001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]
        stops = _make_stops_for_connections()

        result = normalizer.build_connections(stop_times, trips, routes, stops)

        seq_by_pair = {(c.from_stop_id, c.to_stop_id): c.sequence_order for c in result}
        assert seq_by_pair[("ST001", "ST002")] == 1
        assert seq_by_pair[("ST002", "ST003")] == 2


class TestBuildConnectionsDistance:
    """Tests for geodesic distance calculation."""

    def test_distance_is_positive(self, normalizer: Normalizer):
        """Distance between two different stops is positive."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T001", arrival_time="08:05:00", departure_time="08:06:00", stop_id="ST002", stop_sequence=2),
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="SH001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]
        stops = _make_stops_for_connections()

        result = normalizer.build_connections(stop_times, trips, routes, stops)

        assert result[0].distance_meters > 0

    def test_distance_is_reasonable(self, normalizer: Normalizer):
        """Distance between nearby Rio stops should be in a reasonable range (< 20km)."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T001", arrival_time="08:05:00", departure_time="08:06:00", stop_id="ST002", stop_sequence=2),
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="SH001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]
        stops = _make_stops_for_connections()

        result = normalizer.build_connections(stop_times, trips, routes, stops)

        # Central (-22.9, -43.1) to Botafogo (-22.95, -43.18) is roughly 10km
        assert 0 < result[0].distance_meters < 20000

    def test_same_stop_connection_has_zero_distance(self, normalizer: Normalizer):
        """A connection from a stop to itself has zero distance."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T001", arrival_time="08:05:00", departure_time="08:06:00", stop_id="ST001", stop_sequence=2),
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="SH001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]
        stops = _make_stops_for_connections()

        result = normalizer.build_connections(stop_times, trips, routes, stops)

        assert len(result) == 1
        assert result[0].distance_meters == pytest.approx(0.0, abs=1e-6)


class TestBuildConnectionsDeduplication:
    """Tests for deduplication of connections."""

    def test_same_connection_from_multiple_trips_deduplicated(self, normalizer: Normalizer):
        """Same (from_stop, to_stop, route_id) from different trips produces one connection."""
        stop_times = [
            # Trip 1: ST001 → ST002
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T001", arrival_time="08:05:00", departure_time="08:06:00", stop_id="ST002", stop_sequence=2),
            # Trip 2: ST001 → ST002 (same route)
            GtfsStopTime(trip_id="T002", arrival_time="09:00:00", departure_time="09:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T002", arrival_time="09:05:00", departure_time="09:06:00", stop_id="ST002", stop_sequence=2),
        ]
        trips = [
            GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="SH001"),
            GtfsTrip(trip_id="T002", route_id="R001", service_id="SV1", shape_id="SH001"),
        ]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]
        stops = _make_stops_for_connections()

        result = normalizer.build_connections(stop_times, trips, routes, stops)

        assert len(result) == 1
        assert result[0].from_stop_id == "ST001"
        assert result[0].to_stop_id == "ST002"

    def test_same_stops_different_routes_not_deduplicated(self, normalizer: Normalizer):
        """Same stop pair on different routes produces separate connections."""
        stop_times = [
            # Trip 1: ST001 → ST002 on R001
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T001", arrival_time="08:05:00", departure_time="08:06:00", stop_id="ST002", stop_sequence=2),
            # Trip 2: ST001 → ST002 on R002
            GtfsStopTime(trip_id="T002", arrival_time="09:00:00", departure_time="09:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T002", arrival_time="09:05:00", departure_time="09:06:00", stop_id="ST002", stop_sequence=2),
        ]
        trips = [
            GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="SH001"),
            GtfsTrip(trip_id="T002", route_id="R002", service_id="SV1", shape_id="SH002"),
        ]
        routes = [
            GtfsRoute(route_id="R001", route_short_name="474", route_type=700),
            GtfsRoute(route_id="R002", route_short_name="52C", route_type=702),
        ]
        stops = _make_stops_for_connections()

        result = normalizer.build_connections(stop_times, trips, routes, stops)

        assert len(result) == 2
        route_ids = {c.route_id for c in result}
        assert route_ids == {"R001", "R002"}


class TestBuildConnectionsSequenceOrdering:
    """Tests for stop_sequence ordering in connections."""

    def test_stop_times_out_of_order_sorted_by_sequence(self, normalizer: Normalizer):
        """Stop times arriving out of order are sorted by stop_sequence."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:10:00", departure_time="08:11:00", stop_id="ST003", stop_sequence=3),
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T001", arrival_time="08:05:00", departure_time="08:06:00", stop_id="ST002", stop_sequence=2),
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="SH001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]
        stops = _make_stops_for_connections()

        result = normalizer.build_connections(stop_times, trips, routes, stops)

        assert len(result) == 2
        pairs = [(c.from_stop_id, c.to_stop_id) for c in result]
        assert ("ST001", "ST002") in pairs
        assert ("ST002", "ST003") in pairs


class TestBuildConnectionsEdgeCases:
    """Tests for edge cases in build_connections."""

    def test_unknown_trip_skipped(self, normalizer: Normalizer):
        """Stop times referencing unknown trips are skipped."""
        stop_times = [
            GtfsStopTime(trip_id="T999", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T999", arrival_time="08:05:00", departure_time="08:06:00", stop_id="ST002", stop_sequence=2),
        ]
        trips: list[GtfsTrip] = []
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]
        stops = _make_stops_for_connections()

        result = normalizer.build_connections(stop_times, trips, routes, stops)

        assert result == []

    def test_unmapped_route_type_skipped(self, normalizer: Normalizer):
        """Connections for routes with unmapped route_type are skipped."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T001", arrival_time="08:05:00", departure_time="08:06:00", stop_id="ST002", stop_sequence=2),
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="SH001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="VLT1", route_type=0)]  # unmapped
        stops = _make_stops_for_connections()

        result = normalizer.build_connections(stop_times, trips, routes, stops)

        assert result == []

    def test_missing_stop_in_stops_list_skipped(self, normalizer: Normalizer, caplog):
        """Connections referencing stops not in the stops list are skipped with warning."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T001", arrival_time="08:05:00", departure_time="08:06:00", stop_id="ST999", stop_sequence=2),
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="SH001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="474", route_type=700)]
        stops = _make_stops_for_connections()  # ST999 not in this list

        with caplog.at_level(logging.WARNING):
            result = normalizer.build_connections(stop_times, trips, routes, stops)

        assert result == []
        assert "not found" in caplog.text.lower()

    def test_missing_route_skipped(self, normalizer: Normalizer):
        """Connections for trips whose route doesn't exist are skipped."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T001", arrival_time="08:05:00", departure_time="08:06:00", stop_id="ST002", stop_sequence=2),
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R999", service_id="SV1", shape_id="SH001")]
        routes: list[GtfsRoute] = []  # R999 doesn't exist
        stops = _make_stops_for_connections()

        result = normalizer.build_connections(stop_times, trips, routes, stops)

        assert result == []

    def test_brt_mode_assigned_to_connections(self, normalizer: Normalizer):
        """Connections on BRT routes get mode='BRT'."""
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:00:00", departure_time="08:01:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T001", arrival_time="08:05:00", departure_time="08:06:00", stop_id="ST002", stop_sequence=2),
        ]
        trips = [GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="SH001")]
        routes = [GtfsRoute(route_id="R001", route_short_name="52C", route_type=702)]
        stops = _make_stops_for_connections()

        result = normalizer.build_connections(stop_times, trips, routes, stops)

        assert result[0].mode == "BRT"


# ============================================================
# Tests for build_calendar
# ============================================================


class TestBuildCalendarBasic:
    """Tests for basic build_calendar functionality."""

    def test_single_calendar_entry(self, normalizer: Normalizer):
        """A single valid calendar entry is normalized with correct boolean conversion."""
        from app.schemas.gtfs import GtfsCalendar
        from app.services.normalizer import NormalizedCalendar

        calendars = [
            GtfsCalendar(
                service_id="SV001",
                monday=1,
                tuesday=1,
                wednesday=1,
                thursday=1,
                friday=1,
                saturday=0,
                sunday=0,
                start_date="20240101",
                end_date="20241231",
            )
        ]

        result = normalizer.build_calendar(calendars)

        assert len(result) == 1
        assert result[0].service_id == "SV001"
        assert result[0].monday is True
        assert result[0].tuesday is True
        assert result[0].wednesday is True
        assert result[0].thursday is True
        assert result[0].friday is True
        assert result[0].saturday is False
        assert result[0].sunday is False
        assert result[0].start_date == pytest.importorskip("datetime").date(2024, 1, 1)
        assert result[0].end_date == pytest.importorskip("datetime").date(2024, 12, 31)

    def test_multiple_calendar_entries(self, normalizer: Normalizer):
        """Multiple calendar entries are all normalized."""
        from app.schemas.gtfs import GtfsCalendar

        calendars = [
            GtfsCalendar(
                service_id="SV001",
                monday=1, tuesday=1, wednesday=1, thursday=1, friday=1,
                saturday=0, sunday=0,
                start_date="20240101", end_date="20240630",
            ),
            GtfsCalendar(
                service_id="SV002",
                monday=0, tuesday=0, wednesday=0, thursday=0, friday=0,
                saturday=1, sunday=1,
                start_date="20240701", end_date="20241231",
            ),
        ]

        result = normalizer.build_calendar(calendars)

        assert len(result) == 2
        ids = {c.service_id for c in result}
        assert ids == {"SV001", "SV002"}

    def test_empty_calendars(self, normalizer: Normalizer):
        """Empty input produces empty result."""
        from app.schemas.gtfs import GtfsCalendar

        result = normalizer.build_calendar([])
        assert result == []

    def test_all_days_active(self, normalizer: Normalizer):
        """A calendar with all days active converts all to True."""
        from app.schemas.gtfs import GtfsCalendar

        calendars = [
            GtfsCalendar(
                service_id="SV001",
                monday=1, tuesday=1, wednesday=1, thursday=1, friday=1,
                saturday=1, sunday=1,
                start_date="20240101", end_date="20241231",
            )
        ]

        result = normalizer.build_calendar(calendars)

        assert all([
            result[0].monday, result[0].tuesday, result[0].wednesday,
            result[0].thursday, result[0].friday, result[0].saturday,
            result[0].sunday,
        ])

    def test_all_days_inactive(self, normalizer: Normalizer):
        """A calendar with all days inactive converts all to False."""
        from app.schemas.gtfs import GtfsCalendar

        calendars = [
            GtfsCalendar(
                service_id="SV001",
                monday=0, tuesday=0, wednesday=0, thursday=0, friday=0,
                saturday=0, sunday=0,
                start_date="20240101", end_date="20241231",
            )
        ]

        result = normalizer.build_calendar(calendars)

        assert not any([
            result[0].monday, result[0].tuesday, result[0].wednesday,
            result[0].thursday, result[0].friday, result[0].saturday,
            result[0].sunday,
        ])


class TestBuildCalendarDateParsing:
    """Tests for date parsing in build_calendar."""

    def test_date_parsing_yyyymmdd(self, normalizer: Normalizer):
        """Dates in YYYYMMDD format are correctly parsed to date objects."""
        import datetime as dt

        from app.schemas.gtfs import GtfsCalendar

        calendars = [
            GtfsCalendar(
                service_id="SV001",
                monday=1, tuesday=0, wednesday=0, thursday=0, friday=0,
                saturday=0, sunday=0,
                start_date="20230315", end_date="20231120",
            )
        ]

        result = normalizer.build_calendar(calendars)

        assert result[0].start_date == dt.date(2023, 3, 15)
        assert result[0].end_date == dt.date(2023, 11, 20)

    def test_invalid_date_skipped(self, normalizer: Normalizer, caplog):
        """A calendar with invalid date format is skipped with a warning."""
        import logging

        from app.schemas.gtfs import GtfsCalendar

        calendars = [
            GtfsCalendar(
                service_id="SV001",
                monday=1, tuesday=0, wednesday=0, thursday=0, friday=0,
                saturday=0, sunday=0,
                start_date="invalid", end_date="20241231",
            )
        ]

        with caplog.at_level(logging.WARNING):
            result = normalizer.build_calendar(calendars)

        assert result == []
        assert "invalid date" in caplog.text.lower()

    def test_invalid_end_date_skipped(self, normalizer: Normalizer, caplog):
        """A calendar with invalid end_date is skipped."""
        import logging

        from app.schemas.gtfs import GtfsCalendar

        calendars = [
            GtfsCalendar(
                service_id="SV001",
                monday=1, tuesday=0, wednesday=0, thursday=0, friday=0,
                saturday=0, sunday=0,
                start_date="20240101", end_date="20241301",  # month 13 invalid
            )
        ]

        with caplog.at_level(logging.WARNING):
            result = normalizer.build_calendar(calendars)

        assert result == []

    def test_mixed_valid_and_invalid_calendars(self, normalizer: Normalizer):
        """Invalid calendars are skipped without affecting valid ones."""
        from app.schemas.gtfs import GtfsCalendar

        calendars = [
            GtfsCalendar(
                service_id="SV001",
                monday=1, tuesday=1, wednesday=1, thursday=1, friday=1,
                saturday=0, sunday=0,
                start_date="20240101", end_date="20241231",
            ),
            GtfsCalendar(
                service_id="SV002",
                monday=1, tuesday=0, wednesday=0, thursday=0, friday=0,
                saturday=0, sunday=0,
                start_date="bad_date", end_date="20241231",
            ),
            GtfsCalendar(
                service_id="SV003",
                monday=0, tuesday=0, wednesday=0, thursday=0, friday=0,
                saturday=1, sunday=1,
                start_date="20240601", end_date="20241231",
            ),
        ]

        result = normalizer.build_calendar(calendars)

        assert len(result) == 2
        ids = {c.service_id for c in result}
        assert ids == {"SV001", "SV003"}


# ============================================================
# Tests for build_calendar_dates
# ============================================================


class TestBuildCalendarDatesBasic:
    """Tests for basic build_calendar_dates functionality."""

    def test_single_calendar_date(self, normalizer: Normalizer):
        """A single valid calendar date is normalized correctly."""
        import datetime as dt

        from app.schemas.gtfs import GtfsCalendarDate
        from app.services.normalizer import NormalizedCalendarDate

        calendar_dates = [
            GtfsCalendarDate(service_id="SV001", date="20240325", exception_type=1)
        ]

        result = normalizer.build_calendar_dates(calendar_dates)

        assert len(result) == 1
        assert result[0].service_id == "SV001"
        assert result[0].date == dt.date(2024, 3, 25)
        assert result[0].exception_type == 1

    def test_multiple_calendar_dates(self, normalizer: Normalizer):
        """Multiple calendar dates are all normalized."""
        from app.schemas.gtfs import GtfsCalendarDate

        calendar_dates = [
            GtfsCalendarDate(service_id="SV001", date="20240325", exception_type=1),
            GtfsCalendarDate(service_id="SV001", date="20240401", exception_type=2),
            GtfsCalendarDate(service_id="SV002", date="20240501", exception_type=1),
        ]

        result = normalizer.build_calendar_dates(calendar_dates)

        assert len(result) == 3

    def test_empty_calendar_dates(self, normalizer: Normalizer):
        """Empty input produces empty result."""
        from app.schemas.gtfs import GtfsCalendarDate

        result = normalizer.build_calendar_dates([])
        assert result == []

    def test_exception_type_added(self, normalizer: Normalizer):
        """exception_type=1 (added) is preserved."""
        from app.schemas.gtfs import GtfsCalendarDate

        calendar_dates = [
            GtfsCalendarDate(service_id="SV001", date="20240325", exception_type=1)
        ]

        result = normalizer.build_calendar_dates(calendar_dates)

        assert result[0].exception_type == 1

    def test_exception_type_removed(self, normalizer: Normalizer):
        """exception_type=2 (removed) is preserved."""
        from app.schemas.gtfs import GtfsCalendarDate

        calendar_dates = [
            GtfsCalendarDate(service_id="SV001", date="20240325", exception_type=2)
        ]

        result = normalizer.build_calendar_dates(calendar_dates)

        assert result[0].exception_type == 2


class TestBuildCalendarDatesDateParsing:
    """Tests for date parsing in build_calendar_dates."""

    def test_invalid_date_skipped(self, normalizer: Normalizer, caplog):
        """A calendar date with invalid date format is skipped."""
        import logging

        from app.schemas.gtfs import GtfsCalendarDate

        calendar_dates = [
            GtfsCalendarDate(service_id="SV001", date="invalid", exception_type=1)
        ]

        with caplog.at_level(logging.WARNING):
            result = normalizer.build_calendar_dates(calendar_dates)

        assert result == []
        assert "invalid date" in caplog.text.lower()

    def test_mixed_valid_and_invalid_dates(self, normalizer: Normalizer):
        """Invalid dates are skipped without affecting valid ones."""
        from app.schemas.gtfs import GtfsCalendarDate

        calendar_dates = [
            GtfsCalendarDate(service_id="SV001", date="20240325", exception_type=1),
            GtfsCalendarDate(service_id="SV001", date="bad", exception_type=2),
            GtfsCalendarDate(service_id="SV002", date="20240501", exception_type=1),
        ]

        result = normalizer.build_calendar_dates(calendar_dates)

        assert len(result) == 2
        service_ids = [r.service_id for r in result]
        assert "SV001" in service_ids
        assert "SV002" in service_ids


# ============================================================
# Tests for build_frequencies
# ============================================================


class TestBuildFrequenciesBasic:
    """Tests for basic build_frequencies functionality."""

    def test_single_frequency(self, normalizer: Normalizer):
        """A single frequency entry is normalized correctly."""
        from app.schemas.gtfs import GtfsFrequency
        from app.services.normalizer import NormalizedFrequency

        frequencies = [
            GtfsFrequency(
                trip_id="T001",
                start_time="06:00:00",
                end_time="22:00:00",
                headway_secs=600,
                exact_times=0,
            )
        ]

        result = normalizer.build_frequencies(frequencies)

        assert len(result) == 1
        assert result[0].trip_id == "T001"
        assert result[0].start_time == "06:00:00"
        assert result[0].end_time == "22:00:00"
        assert result[0].headway_secs == 600
        assert result[0].exact_times == 0

    def test_multiple_frequencies(self, normalizer: Normalizer):
        """Multiple frequency entries are all normalized."""
        from app.schemas.gtfs import GtfsFrequency

        frequencies = [
            GtfsFrequency(trip_id="T001", start_time="06:00:00", end_time="10:00:00", headway_secs=300, exact_times=1),
            GtfsFrequency(trip_id="T001", start_time="10:00:00", end_time="16:00:00", headway_secs=600, exact_times=0),
            GtfsFrequency(trip_id="T002", start_time="05:00:00", end_time="23:00:00", headway_secs=900, exact_times=0),
        ]

        result = normalizer.build_frequencies(frequencies)

        assert len(result) == 3

    def test_empty_frequencies(self, normalizer: Normalizer):
        """Empty input produces empty result."""
        from app.schemas.gtfs import GtfsFrequency

        result = normalizer.build_frequencies([])
        assert result == []

    def test_exact_times_one(self, normalizer: Normalizer):
        """exact_times=1 is preserved."""
        from app.schemas.gtfs import GtfsFrequency

        frequencies = [
            GtfsFrequency(trip_id="T001", start_time="06:00:00", end_time="22:00:00", headway_secs=600, exact_times=1)
        ]

        result = normalizer.build_frequencies(frequencies)

        assert result[0].exact_times == 1

    def test_large_headway_secs(self, normalizer: Normalizer):
        """Large headway_secs values are preserved."""
        from app.schemas.gtfs import GtfsFrequency

        frequencies = [
            GtfsFrequency(trip_id="T001", start_time="06:00:00", end_time="22:00:00", headway_secs=3600, exact_times=0)
        ]

        result = normalizer.build_frequencies(frequencies)

        assert result[0].headway_secs == 3600

    def test_time_format_preserved(self, normalizer: Normalizer):
        """Time strings including >24h format are preserved as-is."""
        from app.schemas.gtfs import GtfsFrequency

        frequencies = [
            GtfsFrequency(trip_id="T001", start_time="25:00:00", end_time="27:30:00", headway_secs=600, exact_times=0)
        ]

        result = normalizer.build_frequencies(frequencies)

        assert result[0].start_time == "25:00:00"
        assert result[0].end_time == "27:30:00"
