"""Unit tests for GtfsParser."""

import logging

import pytest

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
from app.services.gtfs_parser import GtfsParser


@pytest.fixture
def parser() -> GtfsParser:
    return GtfsParser()


class TestParseShapes:
    """Tests for parse_shapes method."""

    def test_valid_shapes(self, parser: GtfsParser):
        content = (
            "shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence,shape_dist_traveled\n"
            "S001,-22.906,-43.172,1,0.0\n"
            "S001,-22.907,-43.173,2,150.5\n"
        )
        result = parser.parse_shapes(content)
        assert len(result) == 2
        assert result[0].shape_id == "S001"
        assert result[0].shape_pt_lat == -22.906
        assert result[0].shape_pt_lon == -43.172
        assert result[0].shape_pt_sequence == 1
        assert result[0].shape_dist_traveled == 0.0
        assert result[1].shape_pt_sequence == 2
        assert result[1].shape_dist_traveled == 150.5

    def test_shape_without_dist_traveled(self, parser: GtfsParser):
        content = (
            "shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence\n"
            "S001,-22.906,-43.172,1\n"
        )
        result = parser.parse_shapes(content)
        assert len(result) == 1
        assert result[0].shape_dist_traveled is None

    def test_invalid_row_discarded(self, parser: GtfsParser, caplog):
        content = (
            "shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence\n"
            "S001,-22.906,-43.172,1\n"
            "S002,not_a_float,-43.172,2\n"
            "S001,-22.908,-43.174,3\n"
        )
        with caplog.at_level(logging.WARNING):
            result = parser.parse_shapes(content)
        assert len(result) == 2
        assert result[0].shape_id == "S001"
        assert result[0].shape_pt_sequence == 1
        assert result[1].shape_pt_sequence == 3

    def test_empty_content(self, parser: GtfsParser):
        assert parser.parse_shapes("") == []

    def test_only_header(self, parser: GtfsParser):
        content = "shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence\n"
        assert parser.parse_shapes(content) == []


class TestParseRoutes:
    """Tests for parse_routes method."""

    def test_valid_routes(self, parser: GtfsParser):
        content = (
            "route_id,route_short_name,route_long_name,route_type,route_color,agency_id\n"
            "R001,474,Jacarepaguá - Candelária,700,FF0000,AG1\n"
            "R002,BRT01,Transoceânica,702,,\n"
        )
        result = parser.parse_routes(content)
        assert len(result) == 2
        assert result[0].route_id == "R001"
        assert result[0].route_short_name == "474"
        assert result[0].route_long_name == "Jacarepaguá - Candelária"
        assert result[0].route_type == 700
        assert result[0].route_color == "FF0000"
        assert result[1].route_short_name == "BRT01"
        assert result[1].route_color == ""

    def test_invalid_route_discarded(self, parser: GtfsParser, caplog):
        content = (
            "route_id,route_short_name,route_long_name,route_type\n"
            "R001,474,Valid Route,700\n"
            "R002,,Missing Short Name,abc\n"
            "R003,100,Another Valid,3\n"
        )
        with caplog.at_level(logging.WARNING):
            result = parser.parse_routes(content)
        # R002 has invalid route_type (abc is not int) so it's discarded
        assert len(result) == 2
        assert result[0].route_id == "R001"
        assert result[1].route_id == "R003"

    def test_empty_content(self, parser: GtfsParser):
        assert parser.parse_routes("") == []

    def test_only_header(self, parser: GtfsParser):
        content = "route_id,route_short_name,route_long_name,route_type\n"
        assert parser.parse_routes(content) == []


class TestParseStops:
    """Tests for parse_stops method."""

    def test_valid_stops(self, parser: GtfsParser):
        content = (
            "stop_id,stop_name,stop_lat,stop_lon,location_type,parent_station\n"
            "ST001,Central,-22.903,-43.171,0,\n"
            "ST002,Estação Central,-22.904,-43.172,1,\n"
        )
        result = parser.parse_stops(content)
        assert len(result) == 2
        assert result[0].stop_id == "ST001"
        assert result[0].stop_name == "Central"
        assert result[0].stop_lat == -22.903
        assert result[0].location_type == 0
        assert result[1].location_type == 1

    def test_invalid_stop_discarded(self, parser: GtfsParser, caplog):
        content = (
            "stop_id,stop_name,stop_lat,stop_lon\n"
            "ST001,Valid Stop,-22.903,-43.171\n"
            "ST002,Bad Lat,not_a_number,-43.171\n"
        )
        with caplog.at_level(logging.WARNING):
            result = parser.parse_stops(content)
        assert len(result) == 1
        assert result[0].stop_id == "ST001"

    def test_empty_content(self, parser: GtfsParser):
        assert parser.parse_stops("") == []

    def test_only_header(self, parser: GtfsParser):
        content = "stop_id,stop_name,stop_lat,stop_lon\n"
        assert parser.parse_stops(content) == []


class TestParseTrips:
    """Tests for parse_trips method."""

    def test_valid_trips(self, parser: GtfsParser):
        content = (
            "trip_id,route_id,service_id,shape_id,trip_headsign,direction_id\n"
            "T001,R001,SV1,S001,Terminal Alvorada,0\n"
            "T002,R001,SV1,S001,Central,1\n"
        )
        result = parser.parse_trips(content)
        assert len(result) == 2
        assert result[0].trip_id == "T001"
        assert result[0].route_id == "R001"
        assert result[0].trip_headsign == "Terminal Alvorada"
        assert result[1].direction_id == 1

    def test_trip_minimal_fields(self, parser: GtfsParser):
        content = (
            "trip_id,route_id,service_id\n"
            "T001,R001,SV1\n"
        )
        result = parser.parse_trips(content)
        assert len(result) == 1
        assert result[0].shape_id == ""
        assert result[0].trip_headsign == ""
        assert result[0].direction_id == 0

    def test_empty_content(self, parser: GtfsParser):
        assert parser.parse_trips("") == []

    def test_only_header(self, parser: GtfsParser):
        content = "trip_id,route_id,service_id\n"
        assert parser.parse_trips(content) == []


class TestParseStopTimes:
    """Tests for parse_stop_times method."""

    def test_valid_stop_times(self, parser: GtfsParser):
        content = (
            "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
            "T001,08:30:00,08:31:00,ST001,1\n"
            "T001,08:35:00,08:36:00,ST002,2\n"
        )
        result = parser.parse_stop_times(content)
        assert len(result) == 2
        assert result[0].trip_id == "T001"
        assert result[0].arrival_time == "08:30:00"
        assert result[0].stop_sequence == 1
        assert result[1].stop_sequence == 2

    def test_time_over_24h(self, parser: GtfsParser):
        content = (
            "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
            "T001,25:30:00,25:31:00,ST001,1\n"
        )
        result = parser.parse_stop_times(content)
        assert len(result) == 1
        assert result[0].arrival_time == "25:30:00"

    def test_invalid_stop_time_discarded(self, parser: GtfsParser, caplog):
        content = (
            "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
            "T001,08:30:00,08:31:00,ST001,1\n"
            "T001,08:35:00,08:36:00,ST002,not_int\n"
        )
        with caplog.at_level(logging.WARNING):
            result = parser.parse_stop_times(content)
        assert len(result) == 1
        assert result[0].stop_sequence == 1

    def test_empty_content(self, parser: GtfsParser):
        assert parser.parse_stop_times("") == []

    def test_only_header(self, parser: GtfsParser):
        content = "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
        assert parser.parse_stop_times(content) == []


class TestParseFrequencies:
    """Tests for parse_frequencies method."""

    def test_valid_frequencies(self, parser: GtfsParser):
        content = (
            "trip_id,start_time,end_time,headway_secs,exact_times\n"
            "T001,06:00:00,22:00:00,600,0\n"
            "T002,05:00:00,23:00:00,300,1\n"
        )
        result = parser.parse_frequencies(content)
        assert len(result) == 2
        assert result[0].trip_id == "T001"
        assert result[0].headway_secs == 600
        assert result[0].exact_times == 0
        assert result[1].exact_times == 1

    def test_frequency_default_exact_times(self, parser: GtfsParser):
        content = (
            "trip_id,start_time,end_time,headway_secs\n"
            "T001,06:00:00,22:00:00,600\n"
        )
        result = parser.parse_frequencies(content)
        assert len(result) == 1
        assert result[0].exact_times == 0

    def test_invalid_frequency_discarded(self, parser: GtfsParser, caplog):
        content = (
            "trip_id,start_time,end_time,headway_secs\n"
            "T001,06:00:00,22:00:00,600\n"
            "T002,06:00:00,22:00:00,not_int\n"
        )
        with caplog.at_level(logging.WARNING):
            result = parser.parse_frequencies(content)
        assert len(result) == 1
        assert result[0].trip_id == "T001"

    def test_empty_content(self, parser: GtfsParser):
        assert parser.parse_frequencies("") == []

    def test_only_header(self, parser: GtfsParser):
        content = "trip_id,start_time,end_time,headway_secs\n"
        assert parser.parse_frequencies(content) == []


class TestParseCalendar:
    """Tests for parse_calendar method."""

    def test_valid_calendar(self, parser: GtfsParser):
        content = (
            "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
            "SV1,1,1,1,1,1,0,0,20240101,20241231\n"
            "SV2,0,0,0,0,0,1,1,20240101,20241231\n"
        )
        result = parser.parse_calendar(content)
        assert len(result) == 2
        assert result[0].service_id == "SV1"
        assert result[0].monday == 1
        assert result[0].saturday == 0
        assert result[0].start_date == "20240101"
        assert result[1].monday == 0
        assert result[1].saturday == 1

    def test_invalid_calendar_discarded(self, parser: GtfsParser, caplog):
        content = (
            "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
            "SV1,1,1,1,1,1,0,0,20240101,20241231\n"
            "SV2,1,1,1,1,1,not_int,0,20240101,20241231\n"
        )
        with caplog.at_level(logging.WARNING):
            result = parser.parse_calendar(content)
        assert len(result) == 1
        assert result[0].service_id == "SV1"

    def test_empty_content(self, parser: GtfsParser):
        assert parser.parse_calendar("") == []

    def test_only_header(self, parser: GtfsParser):
        content = "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
        assert parser.parse_calendar(content) == []


class TestParseCalendarDates:
    """Tests for parse_calendar_dates method."""

    def test_valid_calendar_dates(self, parser: GtfsParser):
        content = (
            "service_id,date,exception_type\n"
            "SV1,20240325,1\n"
            "SV1,20241225,2\n"
        )
        result = parser.parse_calendar_dates(content)
        assert len(result) == 2
        assert result[0].service_id == "SV1"
        assert result[0].date == "20240325"
        assert result[0].exception_type == 1
        assert result[1].exception_type == 2

    def test_invalid_calendar_date_discarded(self, parser: GtfsParser, caplog):
        content = (
            "service_id,date,exception_type\n"
            "SV1,20240325,1\n"
            "SV2,20240326,not_int\n"
        )
        with caplog.at_level(logging.WARNING):
            result = parser.parse_calendar_dates(content)
        assert len(result) == 1
        assert result[0].service_id == "SV1"

    def test_empty_content(self, parser: GtfsParser):
        assert parser.parse_calendar_dates("") == []

    def test_only_header(self, parser: GtfsParser):
        content = "service_id,date,exception_type\n"
        assert parser.parse_calendar_dates(content) == []


class TestBomHandling:
    """Tests for BOM character handling in CSV headers."""

    def test_bom_in_shapes(self, parser: GtfsParser):
        content = (
            "\ufeffshape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence\n"
            "S001,-22.906,-43.172,1\n"
        )
        result = parser.parse_shapes(content)
        assert len(result) == 1
        assert result[0].shape_id == "S001"

    def test_bom_in_routes(self, parser: GtfsParser):
        content = (
            "\ufeffroute_id,route_short_name,route_long_name,route_type\n"
            "R001,474,Test Route,700\n"
        )
        result = parser.parse_routes(content)
        assert len(result) == 1
        assert result[0].route_id == "R001"


class TestMixedValidInvalid:
    """Tests that valid rows are preserved when invalid rows are interspersed."""

    def test_mixed_shapes(self, parser: GtfsParser, caplog):
        content = (
            "shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence\n"
            "S001,-22.906,-43.172,1\n"
            "S001,invalid,invalid,invalid\n"
            "S001,-22.907,-43.173,3\n"
            ",,,-1\n"
            "S001,-22.908,-43.174,5\n"
        )
        with caplog.at_level(logging.WARNING):
            result = parser.parse_shapes(content)
        assert len(result) == 3
        assert [s.shape_pt_sequence for s in result] == [1, 3, 5]

    def test_mixed_stops(self, parser: GtfsParser, caplog):
        content = (
            "stop_id,stop_name,stop_lat,stop_lon\n"
            "ST001,Valid,-22.903,-43.171\n"
            "ST002,Bad Lat,abc,-43.171\n"
            "ST003,Also Valid,-22.905,-43.173\n"
        )
        with caplog.at_level(logging.WARNING):
            result = parser.parse_stops(content)
        assert len(result) == 2
        assert result[0].stop_id == "ST001"
        assert result[1].stop_id == "ST003"
