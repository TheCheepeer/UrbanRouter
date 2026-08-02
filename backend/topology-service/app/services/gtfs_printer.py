"""GTFS CSV printer — serializes typed Pydantic domain objects back to CSV format."""

import csv
import io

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

# Field order for each GTFS file type (must match GTFS spec)
SHAPES_FIELDS = ["shape_id", "shape_pt_lat", "shape_pt_lon", "shape_pt_sequence", "shape_dist_traveled"]
ROUTES_FIELDS = ["route_id", "route_short_name", "route_long_name", "route_type", "route_color", "agency_id"]
STOPS_FIELDS = ["stop_id", "stop_name", "stop_lat", "stop_lon", "location_type", "parent_station"]
TRIPS_FIELDS = ["trip_id", "route_id", "service_id", "shape_id", "trip_headsign", "direction_id"]
STOP_TIMES_FIELDS = ["trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence"]
FREQUENCIES_FIELDS = ["trip_id", "start_time", "end_time", "headway_secs", "exact_times"]
CALENDAR_FIELDS = [
    "service_id", "monday", "tuesday", "wednesday", "thursday",
    "friday", "saturday", "sunday", "start_date", "end_date",
]
CALENDAR_DATES_FIELDS = ["service_id", "date", "exception_type"]


class GtfsPrinter:
    """Pretty printer — serializa objetos de domínio de volta para CSV GTFS."""

    def _print_csv(self, models: list, fields: list[str]) -> str:
        """Generic CSV printing logic shared by all print methods.

        Args:
            models: List of Pydantic model instances.
            fields: Ordered list of field names for the CSV header.

        Returns:
            CSV content as a string (header row + data rows).
        """
        output = io.StringIO()
        writer = csv.writer(output)

        # Write header row
        writer.writerow(fields)

        # Write data rows
        for model in models:
            data = model.model_dump()
            row = [data.get(field) for field in fields]
            # Replace None with empty string for CSV output
            row = ["" if value is None else value for value in row]
            writer.writerow(row)

        return output.getvalue()

    def print_shapes(self, shapes: list[GtfsShape]) -> str:
        """Serializa lista de GtfsShape → conteúdo CSV válido."""
        return self._print_csv(shapes, SHAPES_FIELDS)

    def print_routes(self, routes: list[GtfsRoute]) -> str:
        """Serializa lista de GtfsRoute → conteúdo CSV válido."""
        return self._print_csv(routes, ROUTES_FIELDS)

    def print_stops(self, stops: list[GtfsStop]) -> str:
        """Serializa lista de GtfsStop → conteúdo CSV válido."""
        return self._print_csv(stops, STOPS_FIELDS)

    def print_trips(self, trips: list[GtfsTrip]) -> str:
        """Serializa lista de GtfsTrip → conteúdo CSV válido."""
        return self._print_csv(trips, TRIPS_FIELDS)

    def print_stop_times(self, stop_times: list[GtfsStopTime]) -> str:
        """Serializa lista de GtfsStopTime → conteúdo CSV válido."""
        return self._print_csv(stop_times, STOP_TIMES_FIELDS)

    def print_frequencies(self, frequencies: list[GtfsFrequency]) -> str:
        """Serializa lista de GtfsFrequency → conteúdo CSV válido."""
        return self._print_csv(frequencies, FREQUENCIES_FIELDS)

    def print_calendar(self, calendars: list[GtfsCalendar]) -> str:
        """Serializa lista de GtfsCalendar → conteúdo CSV válido."""
        return self._print_csv(calendars, CALENDAR_FIELDS)

    def print_calendar_dates(self, dates: list[GtfsCalendarDate]) -> str:
        """Serializa lista de GtfsCalendarDate → conteúdo CSV válido."""
        return self._print_csv(dates, CALENDAR_DATES_FIELDS)
