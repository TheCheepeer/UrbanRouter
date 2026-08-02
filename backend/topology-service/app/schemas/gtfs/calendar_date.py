"""Pydantic schema for GTFS calendar_dates.txt rows."""

from pydantic import BaseModel


class GtfsCalendarDate(BaseModel):
    """Registro de calendar_dates.txt"""

    service_id: str
    date: str  # YYYYMMDD
    exception_type: int  # 1=added, 2=removed
