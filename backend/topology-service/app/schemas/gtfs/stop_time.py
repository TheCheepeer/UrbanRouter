"""Pydantic schema for GTFS stop_times.txt rows."""

from pydantic import BaseModel


class GtfsStopTime(BaseModel):
    """Registro de stop_times.txt"""

    trip_id: str
    arrival_time: str  # HH:MM:SS (pode ser >24h)
    departure_time: str
    stop_id: str
    stop_sequence: int
