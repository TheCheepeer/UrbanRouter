"""ORM model for topology_calendar table."""

import datetime as dt
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class TopologyCalendarModel(Base):
    """Stores GTFS calendar service schedules, partitioned by region."""

    __tablename__ = "topology_calendar"
    __table_args__: dict = {}

    service_id: Mapped[str] = mapped_column(String, primary_key=True)
    region_id: Mapped[str] = mapped_column(String, primary_key=True)
    monday: Mapped[Optional[bool]] = mapped_column(Boolean)
    tuesday: Mapped[Optional[bool]] = mapped_column(Boolean)
    wednesday: Mapped[Optional[bool]] = mapped_column(Boolean)
    thursday: Mapped[Optional[bool]] = mapped_column(Boolean)
    friday: Mapped[Optional[bool]] = mapped_column(Boolean)
    saturday: Mapped[Optional[bool]] = mapped_column(Boolean)
    sunday: Mapped[Optional[bool]] = mapped_column(Boolean)
    start_date: Mapped[Optional[dt.date]] = mapped_column(Date)
    end_date: Mapped[Optional[dt.date]] = mapped_column(Date)
    source_id: Mapped[Optional[str]] = mapped_column(String, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    updated_at: Mapped[Optional[dt.datetime]] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
