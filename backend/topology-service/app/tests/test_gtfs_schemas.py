"""Tests for GTFS Pydantic schemas."""

import pytest
from pydantic import ValidationError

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


class TestGtfsShape:
    """Tests for GtfsShape model."""

    def test_valid_shape(self):
        shape = GtfsShape(
            shape_id="S001",
            shape_pt_lat=-22.906,
            shape_pt_lon=-43.172,
            shape_pt_sequence=1,
        )
        assert shape.shape_id == "S001"
        assert shape.shape_pt_lat == -22.906
        assert shape.shape_dist_traveled is None

    def test_with_dist_traveled(self):
        shape = GtfsShape(
            shape_id="S001",
            shape_pt_lat=-22.9,
            shape_pt_lon=-43.1,
            shape_pt_sequence=2,
            shape_dist_traveled=150.5,
        )
        assert shape.shape_dist_traveled == 150.5

    def test_missing_required_field_raises(self):
        with pytest.raises(ValidationError):
            GtfsShape(shape_id="S001", shape_pt_lat=-22.9, shape_pt_lon=-43.1)


class TestGtfsRoute:
    """Tests for GtfsRoute model."""

    def test_valid_route(self):
        route = GtfsRoute(
            route_id="R001",
            route_short_name="100",
            route_type=3,
        )
        assert route.route_id == "R001"
        assert route.route_short_name == "100"
        assert route.route_long_name == ""
        assert route.route_color == ""
        assert route.agency_id == ""

    def test_all_fields(self):
        route = GtfsRoute(
            route_id="R002",
            route_short_name="BRT01",
            route_long_name="Transoceânica",
            route_type=702,
            route_color="FF0000",
            agency_id="AG1",
        )
        assert route.route_long_name == "Transoceânica"
        assert route.route_color == "FF0000"


class TestGtfsStop:
    """Tests for GtfsStop model."""

    def test_valid_stop(self):
        stop = GtfsStop(
            stop_id="ST001",
            stop_name="Central",
            stop_lat=-22.903,
            stop_lon=-43.171,
        )
        assert stop.location_type == 0
        assert stop.parent_station == ""

    def test_station_type(self):
        stop = GtfsStop(
            stop_id="ST002",
            stop_name="Estação Central",
            stop_lat=-22.903,
            stop_lon=-43.171,
            location_type=1,
            parent_station="",
        )
        assert stop.location_type == 1


class TestGtfsTrip:
    """Tests for GtfsTrip model."""

    def test_valid_trip(self):
        trip = GtfsTrip(
            trip_id="T001",
            route_id="R001",
            service_id="SV1",
        )
        assert trip.shape_id == ""
        assert trip.trip_headsign == ""
        assert trip.direction_id == 0

    def test_all_fields(self):
        trip = GtfsTrip(
            trip_id="T002",
            route_id="R001",
            service_id="SV1",
            shape_id="S001",
            trip_headsign="Terminal Alvorada",
            direction_id=1,
        )
        assert trip.direction_id == 1
        assert trip.trip_headsign == "Terminal Alvorada"


class TestGtfsStopTime:
    """Tests for GtfsStopTime model."""

    def test_valid_stop_time(self):
        st = GtfsStopTime(
            trip_id="T001",
            arrival_time="08:30:00",
            departure_time="08:31:00",
            stop_id="ST001",
            stop_sequence=1,
        )
        assert st.arrival_time == "08:30:00"

    def test_time_over_24h(self):
        st = GtfsStopTime(
            trip_id="T001",
            arrival_time="25:30:00",
            departure_time="25:31:00",
            stop_id="ST001",
            stop_sequence=10,
        )
        assert st.arrival_time == "25:30:00"


class TestGtfsFrequency:
    """Tests for GtfsFrequency model."""

    def test_valid_frequency(self):
        freq = GtfsFrequency(
            trip_id="T001",
            start_time="06:00:00",
            end_time="22:00:00",
            headway_secs=600,
        )
        assert freq.exact_times == 0

    def test_exact_times(self):
        freq = GtfsFrequency(
            trip_id="T001",
            start_time="06:00:00",
            end_time="22:00:00",
            headway_secs=300,
            exact_times=1,
        )
        assert freq.exact_times == 1


class TestGtfsCalendar:
    """Tests for GtfsCalendar model."""

    def test_valid_calendar(self):
        cal = GtfsCalendar(
            service_id="SV1",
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
        assert cal.service_id == "SV1"
        assert cal.saturday == 0
        assert cal.start_date == "20240101"


class TestGtfsCalendarDate:
    """Tests for GtfsCalendarDate model."""

    def test_added_exception(self):
        cd = GtfsCalendarDate(
            service_id="SV1",
            date="20240325",
            exception_type=1,
        )
        assert cd.exception_type == 1

    def test_removed_exception(self):
        cd = GtfsCalendarDate(
            service_id="SV1",
            date="20241225",
            exception_type=2,
        )
        assert cd.exception_type == 2

    def test_missing_required_raises(self):
        with pytest.raises(ValidationError):
            GtfsCalendarDate(service_id="SV1", date="20240101")
