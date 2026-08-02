from typing import Annotated

from app.services.flag_converter import ALLOWED_WIDTHS, get_flag_png
from fastapi import APIRouter, HTTPException, Path, Query
from fastapi.responses import Response

router = APIRouter(prefix="/v1/flags", tags=["Flags"])

_CACHE_HEADER = "public, max-age=31536000, immutable"


@router.get("/{flag_id}.png")
async def get_flag(
    flag_id: Annotated[str, Path(pattern=r"^[a-z0-9-]+$")],
    w: Annotated[int, Query()] = 40,
) -> Response:
    """
    Retorna a bandeira identificada por flag_id em formato PNG.

    - 422: flag_id contém caracteres inválidos (validado pelo regex no Path)
    - 422: w não é um inteiro (validado pelo FastAPI)
    - 400: w é inteiro mas não está em {20, 40, 80}
    - 404: arquivo SVG não encontrado no disco
    """
    if w not in ALLOWED_WIDTHS:
        raise HTTPException(
            status_code=400,
            detail=f"w must be one of: {sorted(ALLOWED_WIDTHS)}",
        )
    try:
        png_bytes = get_flag_png(flag_id, w)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Flag not found: {flag_id}")
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={"Cache-Control": _CACHE_HEADER},
    )
