"""ORM model for topology_frequencies table."""

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class TopologyFrequencyModel(Base):
    """Stores GTFS frequency-based service patterns, partitioned by region."""

    __tablename__ = "topology_frequencies"
    __table_args__: dict = {}

    trip_id: Mapped[str] = mapped_column(String, primary_key=True)
    start_time: Mapped[str] = mapped_column(String, primary_key=True)
    region_id: Mapped[str] = mapped_column(String, primary_key=True)
    end_time: Mapped[Optional[str]] = mapped_column(String)
    headway_secs: Mapped[Optional[int]] = mapped_column(Integer)
    exact_times: Mapped[int] = mapped_column(Integer, default=0)
    source_id: Mapped[Optional[str]] = mapped_column(String, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
