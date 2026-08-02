"""
Módulo cliente HTTP para proxy de requisições ao Topology Service.
Usa o HTTPClientManager singleton compartilhado (httpx.AsyncClient).
"""

from typing import Any

import httpx
from fastapi import HTTPException

from app.config.settings import settings
from app.services.http_manager import HTTPClientManager

TOPOLOGY_BASE_URL = settings.TOPOLOGY_SERVICE_URL

# Timeout específico para o Topology Service: 5s conexão, 10s leitura
TOPOLOGY_TIMEOUT = httpx.Timeout(connect=5.0, read=10.0, write=5.0, pool=5.0)


async def proxy_get(
    path: str, params: dict[str, Any] | None = None
) -> httpx.Response:
    """
    Executa GET no Topology Service e retorna a Response.

    - Se o serviço retornar 4xx, encaminha o status e corpo original.
    - Se o serviço estiver indisponível ou retornar 5xx, levanta HTTPException 502.

    Timeout: 5s conexão, 10s leitura.
    """
    client = HTTPClientManager.get_client()
    url = f"{TOPOLOGY_BASE_URL}{path}"

    try:
        response = await client.get(url, params=params, timeout=TOPOLOGY_TIMEOUT)
    except (httpx.ConnectError, httpx.TimeoutException, httpx.NetworkError) as exc:
        raise HTTPException(
            status_code=502,
            detail="topology-service unavailable",
        ) from exc

    if response.status_code >= 500:
        raise HTTPException(
            status_code=502,
            detail="topology-service unavailable",
        )

    return response
