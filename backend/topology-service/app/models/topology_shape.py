"""ORM model for topology_shapes table."""

from datetime import datetime
from typing import Optional

from geoalchemy2 import Geometry
from sqlalchemy import Boolean, DateTime, String, func, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class TopologyShapeModel(Base):
    """Stores route shapes as LineString geometries."""

    __tablename__ = "topology_shapes"

    # Adicionamos a constraint para garantir que shapes específicas sejam únicas
    # dentro da região, permitindo que a mesma rota tenha múltiplas shapes (ida/volta)
    __table_args__ = (
        UniqueConstraint(
            "shape_id", 
            "region_id", 
            name="uq_topology_shape_upsert"
        ),
    )

    shape_id: Mapped[str] = mapped_column(String, primary_key=True)
    region_id: Mapped[str] = mapped_column(String, primary_key=True)
    route_id: Mapped[Optional[str]] = mapped_column(String, index=True)
    line_code: Mapped[Optional[str]] = mapped_column(String, index=True)
    mode: Mapped[Optional[str]] = mapped_column(String, index=True)
    source_id: Mapped[Optional[str]] = mapped_column(String, index=True)
    geom: Mapped[Optional[str]] = mapped_column(
        Geometry("LINESTRING", srid=4326)
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )