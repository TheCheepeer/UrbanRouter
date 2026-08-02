from typing import Annotated

from app.services.icon_converter import ALLOWED_WIDTHS, get_icon_png
from app.core.redis_client import redis_client
from fastapi import APIRouter, Depends, HTTPException, Path, Query
from fastapi.responses import Response

router = APIRouter(prefix="/v1/icons", tags=["Icons"])

_CACHE_HEADER = "public, max-age=31536000, immutable"


async def validate_icon_mode(icon_id: str = Path(pattern=r"^[a-zA-Z0-9-_]+$")) -> str:
    # A validação de regex acima já impede path traversal
    # O arquivo será validado no disco pela função get_icon_png
    return icon_id

@router.get("/{icon_id}.png")
async def get_icon(
    icon_id: str = Depends(validate_icon_mode),
    w: Annotated[int, Query()] = 32,
) -> Response:
    """
    Retorna o icone identificado por icon_id em formato PNG.

    - 422: icon_id contém caracteres inválidos (validado pelo regex no Path)
    - 422: w não é um inteiro (validado pelo FastAPI)
    - 400: w é inteiro mas não está nas larguras permitidas
    - 404: arquivo SVG não encontrado no disco
    """
    if w not in ALLOWED_WIDTHS:
        raise HTTPException(
            status_code=400,
            detail=f"w must be one of: {sorted(ALLOWED_WIDTHS)}",
        )
    try:
        png_bytes = get_icon_png(icon_id, w)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Icon not found: {icon_id}")
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={"Cache-Control": _CACHE_HEADER},
    )
