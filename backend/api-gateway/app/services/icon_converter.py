from pathlib import Path
import os

import cairosvg
from app.config.settings import settings

ICONS_DIR: str = settings.ICONS_DIR
ALLOWED_WIDTHS: frozenset[int] = frozenset({16, 24, 32, 40, 64})

_cache: dict[tuple[str, int], tuple[float, bytes]] = {}


def get_icon_png(icon_id: str, width: int) -> bytes:
    """
    Retorna bytes PNG para (icon_id, width).
    Lê do cache se disponível e se o arquivo não tiver sido alterado (mtime).
    Usa 'generic_mode.svg' como fallback se o ícone não existir.
    """
    svg_path = Path(ICONS_DIR) / f"{icon_id}.svg"
    
    # Lógica de Fallback
    if not svg_path.exists():
        parts = icon_id.split("-")
        # Se for um icone de parada de serviço (ex: br-rj-rio-brt-stop), tenta o modo puro (brt-stop)
        if len(parts) >= 3 and parts[-1] == "stop":
            mode_fallback = f"{parts[-2]}-stop.svg"
            svg_path = Path(ICONS_DIR) / mode_fallback
        # Se for um icone de veiculo de serviço (ex: br-rj-rio-brt), tenta o modo puro (brt)
        elif len(parts) >= 3:
            mode_fallback = f"{parts[-1]}.svg"
            svg_path = Path(ICONS_DIR) / mode_fallback
            
        if not svg_path.exists():
            svg_path = Path(ICONS_DIR) / "generic_mode.svg"
            if not svg_path.exists():
                raise FileNotFoundError(icon_id)
            
    current_mtime = os.path.getmtime(svg_path)
    
    # Verifica se existe no cache e se está atualizado (Hot Swap)
    cache_key = (icon_id, width)
    if cache_key in _cache:
        cached_mtime, png_bytes = _cache[cache_key]
        if cached_mtime >= current_mtime:
            return png_bytes

    # Converte e armazena no cache
    png_bytes = cairosvg.svg2png(url=str(svg_path), output_width=width)
    _cache[cache_key] = (current_mtime, png_bytes)
    return png_bytes
