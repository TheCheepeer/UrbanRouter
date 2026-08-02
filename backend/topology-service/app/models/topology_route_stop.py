"""ORM model for topology_route_stops table."""

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Integer, String, func, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class TopologyRouteStopModel(Base):
    """Associates stops to routes with sequence ordering."""

    __tablename__ = "topology_route_stops"

    # Restrição de unicidade necessária para o ON CONFLICT DO UPDATE funcionar
    __table_args__ = (
        UniqueConstraint(
            "route_id", 
            "stop_id", 
            "region_id", 
            name="uq_topology_route_stop_upsert"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    route_id: Mapped[Optional[str]] = mapped_column(String, index=True)
    stop_id: Mapped[Optional[str]] = mapped_column(String, index=True)
    line_code: Mapped[Optional[str]] = mapped_column(String, index=True)
    mode: Mapped[Optional[str]] = mapped_column(String, index=True)
    region_id: Mapped[Optional[str]] = mapped_column(String, index=True)
    stop_sequence: Mapped[Optional[int]] = mapped_column(Integer)
    source_id: Mapped[Optional[str]] = mapped_column(String, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )