"""Pydantic schema for GTFS calendar.txt rows."""

from pydantic import BaseModel


class GtfsCalendar(BaseModel):
    """Registro de calendar.txt"""

    service_id: str
    monday: int
    tuesday: int
    wednesday: int
    thursday: int
    friday: int
    saturday: int
    sunday: int
    start_date: str  # YYYYMMDD
    end_date: str
