"""Unit tests for GtfsPrinter."""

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
from app.services.gtfs_printer import GtfsPrinter


@pytest.fixture
def printer() -> GtfsPrinter:
    return GtfsPrinter()


@pytest.fixture
def parser() -> GtfsParser:
    return GtfsParser()


class TestPrintShapes:
    """Tests for print_shapes method."""

    def test_valid_shapes(self, printer: GtfsPrinter):
        shapes = [
            GtfsShape(shape_id="S001", shape_pt_lat=-22.906, shape_pt_lon=-43.172, shape_pt_sequence=1, shape_dist_traveled=0.0),
            GtfsShape(shape_id="S001", shape_pt_lat=-22.907, shape_pt_lon=-43.173, shape_pt_sequence=2, shape_dist_traveled=150.5),
        ]
        result = printer.print_shapes(shapes)
        lines = result.strip().split("\r\n")
        assert lines[0] == "shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence,shape_dist_traveled"
        assert lines[1] == "S001,-22.906,-43.172,1,0.0"
        assert lines[2] == "S001,-22.907,-43.173,2,150.5"

    def test_shape_with_none_dist_traveled(self, printer: GtfsPrinter):
        shapes = [
            GtfsShape(shape_id="S001", shape_pt_lat=-22.906, shape_pt_lon=-43.172, shape_pt_sequence=1),
        ]
        result = printer.print_shapes(shapes)
        lines = result.strip().split("\r\n")
        assert lines[1] == "S001,-22.906,-43.172,1,"

    def test_empty_list(self, printer: GtfsPrinter):
        result = printer.print_shapes([])
        assert result == "shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence,shape_dist_traveled\r\n"


class TestPrintRoutes:
    """Tests for print_routes method."""

    def test_valid_routes(self, printer: GtfsPrinter):
        routes = [
            GtfsRoute(route_id="R001", route_short_name="474", route_long_name="Jacarepaguá - Candelária", route_type=700, route_color="FF0000", agency_id="AG1"),
            GtfsRoute(route_id="R002", route_short_name="BRT01", route_long_name="Transoceânica", route_type=702),
        ]
        result = printer.print_routes(routes)
        lines = result.strip().split("\r\n")
        assert lines[0] == "route_id,route_short_name,route_long_name,route_type,route_color,agency_id"
        assert lines[1] == "R001,474,Jacarepaguá - Candelária,700,FF0000,AG1"
        assert lines[2] == "R002,BRT01,Transoceânica,702,,"

    def test_empty_list(self, printer: GtfsPrinter):
        result = printer.print_routes([])
        assert result == "route_id,route_short_name,route_long_name,route_type,route_color,agency_id\r\n"


class TestPrintStops:
    """Tests for print_stops method."""

    def test_valid_stops(self, printer: GtfsPrinter):
        stops = [
            GtfsStop(stop_id="ST001", stop_name="Central", stop_lat=-22.903, stop_lon=-43.171, location_type=0, parent_station=""),
            GtfsStop(stop_id="ST002", stop_name="Estação Central", stop_lat=-22.904, stop_lon=-43.172, location_type=1),
        ]
        result = printer.print_stops(stops)
        lines = result.strip().split("\r\n")
        assert lines[0] == "stop_id,stop_name,stop_lat,stop_lon,location_type,parent_station"
        assert lines[1] == "ST001,Central,-22.903,-43.171,0,"
        assert lines[2] == "ST002,Estação Central,-22.904,-43.172,1,"

    def test_empty_list(self, printer: GtfsPrinter):
        result = printer.print_stops([])
        assert result == "stop_id,stop_name,stop_lat,stop_lon,location_type,parent_station\r\n"


class TestPrintTrips:
    """Tests for print_trips method."""

    def test_valid_trips(self, printer: GtfsPrinter):
        trips = [
            GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="S001", trip_headsign="Terminal Alvorada", direction_id=0),
            GtfsTrip(trip_id="T002", route_id="R001", service_id="SV1", shape_id="S001", trip_headsign="Central", direction_id=1),
        ]
        result = printer.print_trips(trips)
        lines = result.strip().split("\r\n")
        assert lines[0] == "trip_id,route_id,service_id,shape_id,trip_headsign,direction_id"
        assert lines[1] == "T001,R001,SV1,S001,Terminal Alvorada,0"
        assert lines[2] == "T002,R001,SV1,S001,Central,1"

    def test_empty_list(self, printer: GtfsPrinter):
        result = printer.print_trips([])
        assert result == "trip_id,route_id,service_id,shape_id,trip_headsign,direction_id\r\n"


class TestPrintStopTimes:
    """Tests for print_stop_times method."""

    def test_valid_stop_times(self, printer: GtfsPrinter):
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:30:00", departure_time="08:31:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T001", arrival_time="08:35:00", departure_time="08:36:00", stop_id="ST002", stop_sequence=2),
        ]
        result = printer.print_stop_times(stop_times)
        lines = result.strip().split("\r\n")
        assert lines[0] == "trip_id,arrival_time,departure_time,stop_id,stop_sequence"
        assert lines[1] == "T001,08:30:00,08:31:00,ST001,1"
        assert lines[2] == "T001,08:35:00,08:36:00,ST002,2"

    def test_empty_list(self, printer: GtfsPrinter):
        result = printer.print_stop_times([])
        assert result == "trip_id,arrival_time,departure_time,stop_id,stop_sequence\r\n"


class TestPrintFrequencies:
    """Tests for print_frequencies method."""

    def test_valid_frequencies(self, printer: GtfsPrinter):
        frequencies = [
            GtfsFrequency(trip_id="T001", start_time="06:00:00", end_time="22:00:00", headway_secs=600, exact_times=0),
            GtfsFrequency(trip_id="T002", start_time="05:00:00", end_time="23:00:00", headway_secs=300, exact_times=1),
        ]
        result = printer.print_frequencies(frequencies)
        lines = result.strip().split("\r\n")
        assert lines[0] == "trip_id,start_time,end_time,headway_secs,exact_times"
        assert lines[1] == "T001,06:00:00,22:00:00,600,0"
        assert lines[2] == "T002,05:00:00,23:00:00,300,1"

    def test_empty_list(self, printer: GtfsPrinter):
        result = printer.print_frequencies([])
        assert result == "trip_id,start_time,end_time,headway_secs,exact_times\r\n"


class TestPrintCalendar:
    """Tests for print_calendar method."""

    def test_valid_calendar(self, printer: GtfsPrinter):
        calendars = [
            GtfsCalendar(service_id="SV1", monday=1, tuesday=1, wednesday=1, thursday=1, friday=1, saturday=0, sunday=0, start_date="20240101", end_date="20241231"),
        ]
        result = printer.print_calendar(calendars)
        lines = result.strip().split("\r\n")
        assert lines[0] == "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date"
        assert lines[1] == "SV1,1,1,1,1,1,0,0,20240101,20241231"

    def test_empty_list(self, printer: GtfsPrinter):
        result = printer.print_calendar([])
        assert result == "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\r\n"


class TestPrintCalendarDates:
    """Tests for print_calendar_dates method."""

    def test_valid_calendar_dates(self, printer: GtfsPrinter):
        dates = [
            GtfsCalendarDate(service_id="SV1", date="20240325", exception_type=1),
            GtfsCalendarDate(service_id="SV1", date="20241225", exception_type=2),
        ]
        result = printer.print_calendar_dates(dates)
        lines = result.strip().split("\r\n")
        assert lines[0] == "service_id,date,exception_type"
        assert lines[1] == "SV1,20240325,1"
        assert lines[2] == "SV1,20241225,2"

    def test_empty_list(self, printer: GtfsPrinter):
        result = printer.print_calendar_dates([])
        assert result == "service_id,date,exception_type\r\n"


class TestRoundTrip:
    """Tests that parse → print → parse produces equivalent objects."""

    def test_shapes_round_trip(self, parser: GtfsParser, printer: GtfsPrinter):
        shapes = [
            GtfsShape(shape_id="S001", shape_pt_lat=-22.906, shape_pt_lon=-43.172, shape_pt_sequence=1, shape_dist_traveled=0.0),
            GtfsShape(shape_id="S001", shape_pt_lat=-22.907, shape_pt_lon=-43.173, shape_pt_sequence=2, shape_dist_traveled=150.5),
        ]
        csv_output = printer.print_shapes(shapes)
        parsed = parser.parse_shapes(csv_output)
        assert parsed == shapes

    def test_shapes_round_trip_with_none(self, parser: GtfsParser, printer: GtfsPrinter):
        shapes = [
            GtfsShape(shape_id="S001", shape_pt_lat=-22.906, shape_pt_lon=-43.172, shape_pt_sequence=1),
        ]
        csv_output = printer.print_shapes(shapes)
        parsed = parser.parse_shapes(csv_output)
        assert parsed == shapes

    def test_routes_round_trip(self, parser: GtfsParser, printer: GtfsPrinter):
        routes = [
            GtfsRoute(route_id="R001", route_short_name="474", route_long_name="Jacarepaguá - Candelária", route_type=700, route_color="FF0000", agency_id="AG1"),
            GtfsRoute(route_id="R002", route_short_name="BRT01", route_long_name="Transoceânica", route_type=702),
        ]
        csv_output = printer.print_routes(routes)
        parsed = parser.parse_routes(csv_output)
        assert parsed == routes

    def test_stops_round_trip(self, parser: GtfsParser, printer: GtfsPrinter):
        stops = [
            GtfsStop(stop_id="ST001", stop_name="Central", stop_lat=-22.903, stop_lon=-43.171, location_type=0),
            GtfsStop(stop_id="ST002", stop_name="Estação Central", stop_lat=-22.904, stop_lon=-43.172, location_type=1),
        ]
        csv_output = printer.print_stops(stops)
        parsed = parser.parse_stops(csv_output)
        assert parsed == stops

    def test_trips_round_trip(self, parser: GtfsParser, printer: GtfsPrinter):
        trips = [
            GtfsTrip(trip_id="T001", route_id="R001", service_id="SV1", shape_id="S001", trip_headsign="Terminal Alvorada", direction_id=0),
            GtfsTrip(trip_id="T002", route_id="R001", service_id="SV1", shape_id="S001", trip_headsign="Central", direction_id=1),
        ]
        csv_output = printer.print_trips(trips)
        parsed = parser.parse_trips(csv_output)
        assert parsed == trips

    def test_stop_times_round_trip(self, parser: GtfsParser, printer: GtfsPrinter):
        stop_times = [
            GtfsStopTime(trip_id="T001", arrival_time="08:30:00", departure_time="08:31:00", stop_id="ST001", stop_sequence=1),
            GtfsStopTime(trip_id="T001", arrival_time="25:30:00", departure_time="25:31:00", stop_id="ST002", stop_sequence=2),
        ]
        csv_output = printer.print_stop_times(stop_times)
        parsed = parser.parse_stop_times(csv_output)
        assert parsed == stop_times

    def test_frequencies_round_trip(self, parser: GtfsParser, printer: GtfsPrinter):
        frequencies = [
            GtfsFrequency(trip_id="T001", start_time="06:00:00", end_time="22:00:00", headway_secs=600, exact_times=0),
            GtfsFrequency(trip_id="T002", start_time="05:00:00", end_time="23:00:00", headway_secs=300, exact_times=1),
        ]
        csv_output = printer.print_frequencies(frequencies)
        parsed = parser.parse_frequencies(csv_output)
        assert parsed == frequencies

    def test_calendar_round_trip(self, parser: GtfsParser, printer: GtfsPrinter):
        calendars = [
            GtfsCalendar(service_id="SV1", monday=1, tuesday=1, wednesday=1, thursday=1, friday=1, saturday=0, sunday=0, start_date="20240101", end_date="20241231"),
            GtfsCalendar(service_id="SV2", monday=0, tuesday=0, wednesday=0, thursday=0, friday=0, saturday=1, sunday=1, start_date="20240101", end_date="20241231"),
        ]
        csv_output = printer.print_calendar(calendars)
        parsed = parser.parse_calendar(csv_output)
        assert parsed == calendars

    def test_calendar_dates_round_trip(self, parser: GtfsParser, printer: GtfsPrinter):
        dates = [
            GtfsCalendarDate(service_id="SV1", date="20240325", exception_type=1),
            GtfsCalendarDate(service_id="SV1", date="20241225", exception_type=2),
        ]
        csv_output = printer.print_calendar_dates(dates)
        parsed = parser.parse_calendar_dates(csv_output)
        assert parsed == dates
