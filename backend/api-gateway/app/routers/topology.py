"""
Router FastAPI para endpoints de topologia.
Todos os endpoints exigem token válido via token_validator.
"""

from fastapi import APIRouter, Depends, Path, Query
from fastapi.responses import JSONResponse

from app.auth.dependencies import token_validator
from app.auth.schemas import UserClaims
from app.services.topology_client import proxy_get

router = APIRouter(prefix="/v1/topology", tags=["Topology"])


@router.get("/{region_id}/shapes")
async def get_shapes(
    region_id: str = Path(...),
    mode: str | None = Query(None),
    claims: UserClaims = Depends(token_validator),
):
    """Proxy: GET /v1/{region_id}/shapes?mode={mode}"""
    params = {}
    if mode is not None:
        params["mode"] = mode

    response = await proxy_get(
        f"/v1/{region_id}/shapes", params=params or None
    )
    return JSONResponse(
        content=response.json(), status_code=response.status_code
    )


@router.get("/{region_id}/{mode}/shapes/{line_code}")
async def get_shape_by_line(
    region_id: str = Path(...),
    mode: str = Path(...),
    line_code: str = Path(...),
    claims: UserClaims = Depends(token_validator),
):
    """Proxy: GET /v1/{region_id}/{mode}/shapes/{line_code}"""
    response = await proxy_get(
        f"/v1/{region_id}/{mode}/shapes/{line_code}"
    )
    return JSONResponse(
        content=response.json(), status_code=response.status_code
    )


@router.get("/{region_id}/stops")
async def get_stops(
    region_id: str = Path(...),
    route_id: str | None = Query(None),
    line_code: str | None = Query(None),
    bbox: str | None = Query(None),
    claims: UserClaims = Depends(token_validator),
):
    """Proxy: GET /v1/{region_id}/stops?route_id={route_id}&line_code={line_code}&bbox={bbox}"""
    params = {}
    if route_id is not None:
        params["route_id"] = route_id
    if line_code is not None:
        params["line_code"] = line_code
    if bbox is not None:
        params["bbox"] = bbox

    response = await proxy_get(
        f"/v1/{region_id}/stops", params=params or None
    )
    return JSONResponse(
        content=response.json(), status_code=response.status_code
    )


@router.get("/{region_id}/search")
async def search_topology(
    region_id: str = Path(...),
    q: str = Query(..., min_length=1),
    claims: UserClaims = Depends(token_validator),
):
    """Proxy: GET /v1/{region_id}/search?q={q}"""
    response = await proxy_get(
        f"/v1/{region_id}/search", params={"q": q}
    )
    return JSONResponse(
        content=response.json(), status_code=response.status_code
    )
