"""Pydantic schema for GTFS routes.txt rows."""

from pydantic import BaseModel


class GtfsRoute(BaseModel):
    """Registro de routes.txt"""

    route_id: str
    route_short_name: str  # → line_code
    route_long_name: str = ""
    route_desc: str = ""
    route_type: int
    route_color: str = ""
    agency_id: str = ""
