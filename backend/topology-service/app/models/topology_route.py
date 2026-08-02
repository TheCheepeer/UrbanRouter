"""ORM model for topology_routes table."""

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class TopologyRouteModel(Base):
    """Stores route metadata from GTFS routes.txt, partitioned by region."""

    __tablename__ = "topology_routes"
    __table_args__: dict = {}

    route_id: Mapped[str] = mapped_column(String, primary_key=True)
    region_id: Mapped[str] = mapped_column(String, primary_key=True)
    line_code: Mapped[Optional[str]] = mapped_column(String, index=True)
    route_long_name: Mapped[Optional[str]] = mapped_column(String)
    route_color: Mapped[Optional[str]] = mapped_column(String)
    route_type: Mapped[Optional[int]] = mapped_column(Integer)
    mode: Mapped[Optional[str]] = mapped_column(String, index=True)
    source_id: Mapped[Optional[str]] = mapped_column(String, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
