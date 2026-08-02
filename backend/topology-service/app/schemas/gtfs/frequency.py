"""Pydantic schema for GTFS frequencies.txt rows."""

from pydantic import BaseModel


class GtfsFrequency(BaseModel):
    """Registro de frequencies.txt"""

    trip_id: str
    start_time: str
    end_time: str
    headway_secs: int
    exact_times: int = 0
