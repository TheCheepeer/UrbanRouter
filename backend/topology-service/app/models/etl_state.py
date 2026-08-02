"""ORM model for etl_processing_state table."""

from datetime import datetime
from typing import Any, Optional

from sqlalchemy import DateTime, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class EtlStateModel(Base):
    """Tracks ETL processing state per region and source."""

    __tablename__ = "etl_processing_state"

    region_id: Mapped[str] = mapped_column(String, primary_key=True)
    source_id: Mapped[str] = mapped_column(String, primary_key=True)
    last_modified: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_success_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True)
    )
    total_shapes: Mapped[int] = mapped_column(Integer, default=0)
    total_stops: Mapped[int] = mapped_column(Integer, default=0)
    total_routes: Mapped[int] = mapped_column(Integer, default=0)
    errors: Mapped[Optional[Any]] = mapped_column(JSONB, nullable=True)
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
