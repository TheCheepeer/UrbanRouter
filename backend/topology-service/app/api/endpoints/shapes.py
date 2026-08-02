"""Endpoints para consulta de shapes (traçados de rotas) de topologia."""

import json
import logging
from typing import Optional

import orjson
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from geoalchemy2.functions import ST_AsGeoJSON
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.redis_client import redis_client
from app.models.topology_shape import TopologyShapeModel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1", tags=["Shapes"])


@router.get(
    "/{region_id}/shapes",
    summary="Todas as shapes ativas da região",
    description=(
        "Retorna todas as shapes ativas como FeatureCollection GeoJSON. "
        "Suporta filtro opcional por modal via query param `mode`."
    ),
)
async def get_shapes(
    region_id: str,
    mode: Optional[str] = Query(None, description="Filtrar por modal (ex: BUS, BRT)"),
    db: AsyncSession = Depends(get_db),
):
    """
    Lista todas as shapes ativas de uma região como FeatureCollection GeoJSON.
    Consulta diretamente o PostGIS (muitas shapes para cache individual).
    Filtra opcionalmente por mode.
    """
    stmt = select(
        TopologyShapeModel.shape_id,
        TopologyShapeModel.line_code,
        TopologyShapeModel.mode,
        TopologyShapeModel.route_id,
        ST_AsGeoJSON(TopologyShapeModel.geom).label("geojson"),
    ).where(
        TopologyShapeModel.region_id == region_id,
        TopologyShapeModel.is_active == True,  # noqa: E712
    )

    if mode:
        stmt = stmt.where(TopologyShapeModel.mode == mode)

    result = await db.execute(stmt)
    rows = result.all()

    features = []
    for row in rows:
        if row.geojson is None:
            continue
        geometry = json.loads(row.geojson)
        feature = {
            "type": "Feature",
            "geometry": geometry,
            "properties": {
                "shape_id": row.shape_id,
                "line_code": row.line_code,
                "mode": row.mode,
                "route_id": row.route_id,
            },
        }
        features.append(feature)

    feature_collection = {"type": "FeatureCollection", "features": features}

    return Response(
        content=orjson.dumps(feature_collection), media_type="application/json"
    )


@router.get(
    "/{region_id}/{mode}/shapes/{line_code}",
    summary="Shape específica por line_code",
    description=(
        "Retorna a geometria GeoJSON Feature de uma shape específica. "
        "Tenta Redis primeiro (fast path); fallback para PostGIS se Redis indisponível."
    ),
)
async def get_shape_by_line_code(
    region_id: str,
    mode: str,
    line_code: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Retorna uma shape específica como GeoJSON Feature.
    Fast path: Redis cache.
    Fallback: PostGIS query.
    """
    # Fast path: try Redis first
    redis_key = f"topology:{region_id}:{mode}:shape:{line_code}"

    try:
        if redis_client.is_connected:
            raw = await redis_client.instance.get(redis_key)
            if raw is not None:
                # Redis retorna string (decode_responses=True) ou bytes
                if isinstance(raw, bytes):
                    data = orjson.loads(raw)
                else:
                    data = orjson.loads(raw.encode("utf-8"))
                return Response(
                    content=orjson.dumps(data), media_type="application/json"
                )
    except Exception as e:
        logger.warning("Redis indisponível para shape lookup, fallback PostGIS: %s", e)

    # Fallback: query PostGIS
    stmt = select(
        TopologyShapeModel.shape_id,
        TopologyShapeModel.line_code,
        TopologyShapeModel.mode,
        TopologyShapeModel.route_id,
        ST_AsGeoJSON(TopologyShapeModel.geom).label("geojson"),
    ).where(
        TopologyShapeModel.region_id == region_id,
        TopologyShapeModel.mode == mode,
        TopologyShapeModel.line_code == line_code,
        TopologyShapeModel.is_active == True,  # noqa: E712
    )

    result = await db.execute(stmt)
    rows = result.all()

    if not rows:
        raise HTTPException(
            status_code=404,
            detail=f"Shape não encontrada: region={region_id}, mode={mode}, line_code={line_code}",
        )

    features = []
    for row in rows:
        if row.geojson is None:
            continue
        geometry = json.loads(row.geojson)
        features.append({
            "type": "Feature",
            "geometry": geometry,
            "properties": {
                "shape_id": row.shape_id,
                "line_code": row.line_code,
                "mode": row.mode,
                "route_id": row.route_id,
            },
        })

    feature_collection = {"type": "FeatureCollection", "features": features}

    return Response(content=orjson.dumps(feature_collection), media_type="application/json")
