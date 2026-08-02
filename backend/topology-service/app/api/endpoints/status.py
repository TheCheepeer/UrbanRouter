"""Endpoints for health check and ETL processing status."""

import logging
from typing import Any

import orjson
from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.etl_state import EtlStateModel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1", tags=["Status"])


@router.get(
    "/health",
    summary="Health check",
    description="Returns service health status.",
)
async def health():
    """Simple health check — returns ok when the service is operational."""
    return Response(
        content=orjson.dumps({"status": "ok", "service": "topology-service"}),
        media_type="application/json",
    )


@router.get(
    "/status",
    summary="ETL processing status",
    description=(
        "Returns aggregated status of the last ETL processing cycle "
        "across all regions and sources."
    ),
)
async def status(db: AsyncSession = Depends(get_db)):
    """Query all ETL state rows and return aggregated processing status."""
    stmt = select(EtlStateModel)
    result = await db.execute(stmt)
    rows = result.scalars().all()

    if not rows:
        payload: dict[str, Any] = {
            "last_run_at": None,
            "last_success_at": None,
            "regions_processed": 0,
            "total_shapes": 0,
            "total_stops": 0,
            "total_routes": 0,
            "errors": [],
        }
        return Response(
            content=orjson.dumps(payload), media_type="application/json"
        )

    # Aggregate across all sources
    last_run_at = max(
        (r.last_run_at for r in rows if r.last_run_at is not None), default=None
    )
    last_success_at = max(
        (r.last_success_at for r in rows if r.last_success_at is not None),
        default=None,
    )
    regions_processed = len({r.region_id for r in rows})
    total_shapes = sum(r.total_shapes or 0 for r in rows)
    total_stops = sum(r.total_stops or 0 for r in rows)
    total_routes = sum(r.total_routes or 0 for r in rows)

    # Collect all non-null errors from all sources
    errors: list[Any] = []
    for r in rows:
        if r.errors is not None:
            if isinstance(r.errors, list):
                errors.extend(r.errors)
            else:
                errors.append(r.errors)

    payload = {
        "last_run_at": last_run_at.isoformat() if last_run_at else None,
        "last_success_at": last_success_at.isoformat() if last_success_at else None,
        "regions_processed": regions_processed,
        "total_shapes": total_shapes,
        "total_stops": total_stops,
        "total_routes": total_routes,
        "errors": errors,
    }

    return Response(content=orjson.dumps(payload), media_type="application/json")
