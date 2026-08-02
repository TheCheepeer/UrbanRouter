"""Admin endpoints for topology data lifecycle management."""

import logging

import orjson
from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.repositories.topology_repository import TopologyRepository

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1", tags=["Admin"])


@router.post(
    "/admin/purge",
    summary="Hard-delete inactive topology records",
    description=(
        "Physically deletes topology records that have been inactive "
        "(is_active=false) for longer than the specified number of days. "
        "Default threshold is 90 days."
    ),
)
async def purge_inactive(
    older_than_days: int = Query(
        default=90,
        ge=1,
        description="Delete inactive records older than this many days",
    ),
    db: AsyncSession = Depends(get_db),
):
    """Hard-delete inactive records older than N days across all topology tables."""
    repo = TopologyRepository(db)
    deleted_count = await repo.hard_delete_inactive(older_than_days)
    await db.commit()

    logger.info(
        "Purged %d inactive records older than %d days",
        deleted_count,
        older_than_days,
    )

    return Response(
        content=orjson.dumps({
            "deleted_count": deleted_count,
            "older_than_days": older_than_days,
        }),
        media_type="application/json",
    )
