"""ORM model for topology_connections table."""

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, Integer, String, func, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class TopologyConnectionModel(Base):
    """Stores connections between consecutive stops on a route."""

    __tablename__ = "topology_connections"

    # Restrição de unicidade necessária para o ON CONFLICT DO UPDATE funcionar
    __table_args__ = (
        UniqueConstraint(
            "from_stop_id", 
            "to_stop_id", 
            "route_id", 
            "region_id", 
            name="uq_topology_connection_upsert"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    from_stop_id: Mapped[Optional[str]] = mapped_column(String, index=True)
    to_stop_id: Mapped[Optional[str]] = mapped_column(String, index=True)
    route_id: Mapped[Optional[str]] = mapped_column(String, index=True)
    shape_id: Mapped[Optional[str]] = mapped_column(String)
    mode: Mapped[Optional[str]] = mapped_column(String, index=True)
    region_id: Mapped[Optional[str]] = mapped_column(String, index=True)
    sequence_order: Mapped[Optional[int]] = mapped_column(Integer)
    distance_meters: Mapped[Optional[float]] = mapped_column(Float)
    source_id: Mapped[Optional[str]] = mapped_column(String, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )