"""ORM model for topology_calendar_dates table."""

import datetime as dt
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class TopologyCalendarDateModel(Base):
    """Stores GTFS calendar date exceptions, partitioned by region."""

    __tablename__ = "topology_calendar_dates"
    __table_args__: dict = {}

    service_id: Mapped[str] = mapped_column(String, primary_key=True)
    date: Mapped[dt.date] = mapped_column(Date, primary_key=True)
    region_id: Mapped[str] = mapped_column(String, primary_key=True)
    exception_type: Mapped[Optional[int]] = mapped_column(Integer)
    source_id: Mapped[Optional[str]] = mapped_column(String, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    updated_at: Mapped[Optional[dt.datetime]] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
