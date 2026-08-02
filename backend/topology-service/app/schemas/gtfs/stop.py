"""Pydantic schema for GTFS stops.txt rows."""

from pydantic import BaseModel


class GtfsStop(BaseModel):
    """Registro de stops.txt"""

    stop_id: str
    stop_name: str
    stop_lat: float
    stop_lon: float
    location_type: int = 0  # 0=stop, 1=station
    parent_station: str = ""
