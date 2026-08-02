"""ORM model for topology_stops table."""

from datetime import datetime
from typing import Optional

from geoalchemy2 import Geometry
from sqlalchemy import Boolean, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class TopologyStopModel(Base):
    """Stores transit stops as Point geometries, partitioned by region."""

    __tablename__ = "topology_stops"
    __table_args__: dict = {}

    stop_id: Mapped[str] = mapped_column(String, primary_key=True)
    region_id: Mapped[str] = mapped_column(String, primary_key=True)
    stop_name: Mapped[Optional[str]] = mapped_column(String, index=True)
    geom: Mapped[Optional[str]] = mapped_column(
        Geometry("POINT", srid=4326)
    )
    location_type: Mapped[int] = mapped_column(Integer, default=0)
    source_id: Mapped[Optional[str]] = mapped_column(String, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
