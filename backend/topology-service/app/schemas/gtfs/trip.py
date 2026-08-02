"""Pydantic schema for GTFS trips.txt rows."""

from pydantic import BaseModel


class GtfsTrip(BaseModel):
    """Registro de trips.txt"""

    trip_id: str
    route_id: str
    service_id: str
    shape_id: str = ""
    trip_headsign: str = ""
    direction_id: int = 0
