from pathlib import Path

import cairosvg
from app.config.settings import settings

FLAGS_DIR: str = settings.FLAGS_DIR
ALLOWED_WIDTHS: frozenset[int] = frozenset({20, 40, 80})

_cache: dict[tuple[str, int], bytes] = {}


def get_flag_png(flag_id: str, width: int) -> bytes:
    """
    Retorna bytes PNG para (flag_id, width).
    Lê do cache se disponível; caso contrário converte via cairosvg e armazena.

    Raises:
        FileNotFoundError: se o SVG correspondente a flag_id não existir em FLAGS_DIR.
    """
    if (flag_id, width) in _cache:
        return _cache[(flag_id, width)]

    svg_path = Path(FLAGS_DIR) / f"{flag_id}.svg"
    if not svg_path.exists():
        raise FileNotFoundError(flag_id)

    png_bytes: bytes = cairosvg.svg2png(url=str(svg_path), output_width=width)
    _cache[(flag_id, width)] = png_bytes
    return png_bytes
