"""Endpoints para consulta de stops (paradas) de topologia."""

import json
import logging
from typing import Optional

import orjson
from fastapi import APIRouter, Depends, Query, Response
from geoalchemy2.functions import ST_AsGeoJSON, ST_Intersects, ST_MakeEnvelope
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.topology_route_stop import TopologyRouteStopModel
from app.models.topology_stop import TopologyStopModel
from app.models.topology_route import TopologyRouteModel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1", tags=["Stops"])


@router.get(
    "/{region_id}/stops",
    summary="Todas as paradas ativas da região",
    description=(
        "Retorna todas as paradas ativas como FeatureCollection GeoJSON. "
        "Suporta filtro opcional por rota via `route_id` e filtro espacial via `bbox`."
    ),
)
async def get_stops(
    region_id: str,
    route_id: Optional[str] = Query(
        None, description="Filtrar por rota (route_id)"
    ),
    line_code: Optional[str] = Query(
        None, description="Filtrar por código da linha (line_code)"
    ),
    bbox: Optional[str] = Query(
        None,
        description="Bounding box: min_lon,min_lat,max_lon,max_lat",
    ),
    db: AsyncSession = Depends(get_db),
):
    """
    Lista todas as paradas ativas de uma região como FeatureCollection GeoJSON.
    Consulta diretamente o PostGIS.
    Filtra opcionalmente por route_id ou line_code (via join com topology_route_stops)
    e por bbox (filtro espacial).
    """
    # Subquery to aggregate lines passing through each stop
    lines_subq = (
        select(
            TopologyRouteStopModel.stop_id,
            func.json_agg(
                func.json_build_object(
                    "line_code", TopologyRouteStopModel.line_code,
                    "mode", TopologyRouteStopModel.mode,
                    "route_id", TopologyRouteStopModel.route_id,
                    "region_id", TopologyRouteStopModel.region_id,
                    "route_long_name", TopologyRouteModel.route_long_name
                )
            ).label("lines")
        )
        .join(
            TopologyRouteModel,
            (TopologyRouteStopModel.route_id == TopologyRouteModel.route_id)
            & (TopologyRouteStopModel.region_id == TopologyRouteModel.region_id),
        )
        .where(
            TopologyRouteStopModel.region_id == region_id,
            TopologyRouteStopModel.is_active == True,  # noqa: E712
            TopologyRouteModel.is_active == True,  # noqa: E712
        )
        .group_by(TopologyRouteStopModel.stop_id)
        .subquery()
    )

    stmt = select(
        TopologyStopModel.stop_id,
        TopologyStopModel.stop_name,
        TopologyStopModel.region_id,
        TopologyStopModel.location_type,
        ST_AsGeoJSON(TopologyStopModel.geom).label("geojson"),
        lines_subq.c.lines,
    ).outerjoin(
        lines_subq, TopologyStopModel.stop_id == lines_subq.c.stop_id
    ).where(
        TopologyStopModel.region_id == region_id,
        TopologyStopModel.is_active == True,  # noqa: E712
    )

    # Filter by route_id or line_code: join with topology_route_stops
    if route_id or line_code:
        stmt = stmt.join(
            TopologyRouteStopModel,
            (TopologyRouteStopModel.stop_id == TopologyStopModel.stop_id)
            & (TopologyRouteStopModel.region_id == TopologyStopModel.region_id),
        ).where(
            TopologyRouteStopModel.is_active == True,  # noqa: E712
        )
        if route_id:
            stmt = stmt.where(TopologyRouteStopModel.route_id == route_id)
        elif line_code:
            stmt = stmt.where(TopologyRouteStopModel.line_code == line_code)

    # Filter by bounding box (spatial filter)
    if bbox:
        try:
            parts = bbox.split(",")
            if len(parts) != 4:
                raise ValueError("bbox must have exactly 4 values")
            min_lon, min_lat, max_lon, max_lat = (float(p) for p in parts)
            envelope = ST_MakeEnvelope(min_lon, min_lat, max_lon, max_lat, 4326)
            stmt = stmt.where(ST_Intersects(TopologyStopModel.geom, envelope))
        except (ValueError, TypeError) as e:
            logger.warning("Invalid bbox parameter '%s': %s", bbox, e)
            # Return empty collection for invalid bbox
            return Response(
                content=orjson.dumps(
                    {"type": "FeatureCollection", "features": []}
                ),
                media_type="application/json",
            )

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
                "stop_id": row.stop_id,
                "stop_name": row.stop_name,
                "region_id": row.region_id,
                "location_type": row.location_type,
                "lines": json.loads(row.lines) if isinstance(row.lines, str) else (row.lines or []),
            },
        }
        features.append(feature)

    feature_collection = {"type": "FeatureCollection", "features": features}

    return Response(
        content=orjson.dumps(feature_collection), media_type="application/json"
    )
