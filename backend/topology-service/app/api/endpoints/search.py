"""Endpoint para busca textual em rotas e paradas de topologia."""

import logging
from typing import Optional

import orjson
from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import case, func, literal, select, union_all
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.topology_route import TopologyRouteModel
from app.models.topology_stop import TopologyStopModel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1", tags=["Search"])

MAX_RESULTS = 20


@router.get(
    "/{region_id}/search",
    summary="Busca textual em rotas e paradas",
    description=(
        "Busca fuzzy por rotas (line_code, route_long_name) e paradas (stop_name). "
        "Retorna até 20 resultados ordenados por relevância: "
        "correspondências exatas no início do texto primeiro, depois parciais por similaridade."
    ),
)
async def search(
    region_id: str,
    q: Optional[str] = Query(
        None,
        min_length=1,
        description="Termo de busca (mínimo 1 caractere)",
    ),
    db: AsyncSession = Depends(get_db),
):
    """
    Busca textual unificada em rotas e paradas de uma região.

    Usa pg_trgm para fuzzy matching e ILIKE para prefix matching.
    Ordenação:
      1. Exact prefix matches (line_code ou stop_name começa com o termo)
      2. Partial matches ordenados por similarity score
    """
    if not q or not q.strip():
        return Response(
            content=orjson.dumps([]),
            media_type="application/json",
        )

    term = q.strip()
    sim_threshold = 0.7 if term.isdigit() else 0.3

    # --- Route search: match on line_code and route_long_name ---
    route_prefix_priority = case(
        (TopologyRouteModel.line_code.ilike(f"{term}%"), literal(0)),
        (TopologyRouteModel.route_long_name.ilike(f"{term}%"), literal(0)),
        (TopologyRouteModel.route_long_name.ilike(f"% {term}%"), literal(1)), # Match in the middle of words
        else_=literal(2),
    )

    route_similarity = func.greatest(
        func.word_similarity(term, TopologyRouteModel.line_code),
        func.word_similarity(term, TopologyRouteModel.route_long_name),
    )

    routes_stmt = (
        select(
            literal("route").label("type"),
            TopologyRouteModel.route_id.label("id"),
            TopologyRouteModel.line_code.label("name"),
            TopologyRouteModel.route_long_name.label("detail"),
            TopologyRouteModel.route_color.label("color"),
            TopologyRouteModel.mode.label("mode"),
            route_prefix_priority.label("priority"),
            route_similarity.label("similarity"),
        )
        .where(
            TopologyRouteModel.region_id == region_id,
            TopologyRouteModel.is_active == True,  # noqa: E712
        )
        .where(
            (TopologyRouteModel.line_code.ilike(f"%{term}%"))
            | (TopologyRouteModel.route_long_name.ilike(f"%{term}%"))
            | (func.word_similarity(term, TopologyRouteModel.line_code) > sim_threshold)
            | (func.word_similarity(term, TopologyRouteModel.route_long_name) > sim_threshold)
        )
    )

    # --- Stop search: match on stop_name ---
    stop_prefix_priority = case(
        (TopologyStopModel.stop_name.ilike(f"{term}%"), literal(0)),
        (TopologyStopModel.stop_name.ilike(f"% {term}%"), literal(1)),
        else_=literal(2),
    )

    stop_similarity = func.word_similarity(term, TopologyStopModel.stop_name)

    stops_stmt = (
        select(
            literal("stop").label("type"),
            TopologyStopModel.stop_id.label("id"),
            TopologyStopModel.stop_name.label("name"),
            literal(None).label("detail"),
            literal(None).label("color"),
            literal(None).label("mode"),
            stop_prefix_priority.label("priority"),
            stop_similarity.label("similarity"),
        )
        .where(
            TopologyStopModel.region_id == region_id,
            TopologyStopModel.is_active == True,  # noqa: E712
        )
        .where(
            (TopologyStopModel.stop_name.ilike(f"%{term}%"))
            | (func.word_similarity(term, TopologyStopModel.stop_name) > sim_threshold)
        )
    )

    # --- Combine and order ---
    combined = union_all(routes_stmt, stops_stmt).subquery()

    final_stmt = (
        select(
            combined.c.type,
            combined.c.id,
            combined.c.name,
            combined.c.detail,
            combined.c.color,
            combined.c.mode,
        )
        .order_by(combined.c.priority.asc(), combined.c.similarity.desc())
        .limit(MAX_RESULTS)
    )

    result = await db.execute(final_stmt)
    rows = result.all()

    items = []
    for row in rows:
        item = {
            "type": row.type,
            "id": row.id,
            "name": row.name,
        }
        if row.type == "route":
            item["route_long_name"] = row.detail
            item["route_color"] = row.color
            item["mode"] = row.mode
        items.append(item)

    return Response(
        content=orjson.dumps(items),
        media_type="application/json",
    )
