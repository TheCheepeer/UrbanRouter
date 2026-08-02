"""Pydantic schema for GTFS shapes.txt rows."""

from pydantic import BaseModel


class GtfsShape(BaseModel):
    """Registro individual de shapes.txt"""

    shape_id: str
    shape_pt_lat: float
    shape_pt_lon: float
    shape_pt_sequence: int
    shape_dist_traveled: float | None = None
