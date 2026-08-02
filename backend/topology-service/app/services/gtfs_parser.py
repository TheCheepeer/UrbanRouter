"""GTFS CSV parser — converts raw CSV content into typed Pydantic domain objects."""

import csv
import io
import logging
from typing import TypeVar

from pydantic import BaseModel, ValidationError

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

T = TypeVar("T", bound=BaseModel)


class GtfsParser:
    """Parser de arquivos CSV GTFS para objetos de domínio tipados."""

    def _parse_csv(self, content: str, model: type[T], file_type: str) -> list[T]:
        """Generic CSV parsing logic shared by all parse methods.

        Args:
            content: Full CSV content string (with header row).
            model: Pydantic model class to validate each row against.
            file_type: Name of the GTFS file (for logging purposes).

        Returns:
            List of valid parsed Pydantic model instances.
        """
        if not content or not content.strip():
            return []

        # Strip BOM if present
        if content.startswith("\ufeff"):
            content = content[1:]

        reader = csv.DictReader(io.StringIO(content))
        results: list[T] = []

        for line_number, row in enumerate(reader, start=2):  # line 1 is header
            try:
                # Remove empty string values so Pydantic uses field defaults
                cleaned = {k: v for k, v in row.items() if v != ""}
                obj = model.model_validate(cleaned)
                results.append(obj)
            except ValidationError as e:
                logger.warning(
                    "Invalid GTFS record discarded",
                    extra={
                        "line_number": line_number,
                        "file_type": file_type,
                        "error": str(e),
                    },
                )

        return results

    def parse_shapes(self, content: str) -> list[GtfsShape]:
        """Parseia shapes.txt → lista de GtfsShape."""
        return self._parse_csv(content, GtfsShape, "shapes.txt")

    def parse_routes(self, content: str) -> list[GtfsRoute]:
        """Parseia routes.txt → lista de GtfsRoute."""
        return self._parse_csv(content, GtfsRoute, "routes.txt")

    def parse_stops(self, content: str) -> list[GtfsStop]:
        """Parseia stops.txt → lista de GtfsStop."""
        return self._parse_csv(content, GtfsStop, "stops.txt")

    def parse_trips(self, content: str) -> list[GtfsTrip]:
        """Parseia trips.txt → lista de GtfsTrip."""
        return self._parse_csv(content, GtfsTrip, "trips.txt")

    def parse_stop_times(self, content: str) -> list[GtfsStopTime]:
        """Parseia stop_times.txt → lista de GtfsStopTime."""
        return self._parse_csv(content, GtfsStopTime, "stop_times.txt")

    def parse_frequencies(self, content: str) -> list[GtfsFrequency]:
        """Parseia frequencies.txt → lista de GtfsFrequency."""
        return self._parse_csv(content, GtfsFrequency, "frequencies.txt")

    def parse_calendar(self, content: str) -> list[GtfsCalendar]:
        """Parseia calendar.txt → lista de GtfsCalendar."""
        return self._parse_csv(content, GtfsCalendar, "calendar.txt")

    def parse_calendar_dates(self, content: str) -> list[GtfsCalendarDate]:
        """Parseia calendar_dates.txt → lista de GtfsCalendarDate."""
        return self._parse_csv(content, GtfsCalendarDate, "calendar_dates.txt")
