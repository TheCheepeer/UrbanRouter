import asyncio
from typing import Any, Dict, List

import orjson
from app.auth.schemas import UserClaims
from app.config.settings import settings
from app.schemas.requests import Subscription
from app.services.http_manager import HTTPClientManager

FLEET_SERVICE_URL = settings.FLEET_SERVICE_URL


def _internal_user_headers(user: UserClaims) -> Dict[str, str]:
    """Serialize UserClaims to JSON and return as X-Internal-User header dict."""
    payload = {
        "sub": user.sub,
        "email": user.email,
        "name": user.name,
        "realm_access": user.realm_access,
    }
    return {"X-Internal-User": orjson.dumps(payload).decode("utf-8")}


async def fetch_fleet_data(
    subscription: Subscription, user: UserClaims
) -> List[Dict[str, Any]]:
    """
    Executa uma chamada GET para o microsserviço fleet-service.
    Retorna apenas a LISTA de features (ônibus), sem o cabeçalho GeoJSON.
    """
    client = HTTPClientManager.get_client()

    url = f"{FLEET_SERVICE_URL}/v1/{subscription.region_id}/{subscription.mode}"

    params = {}
    if subscription.lines:
        params = {"line": subscription.lines}

    try:
        response = await client.get(
            url, params=params, headers=_internal_user_headers(user)
        )

        if response.status_code == 200:
            data = response.json()
            return data.get("features", [])

        print(f"[Gateway Warning] Erro {response.status_code} ao buscar {url}")
        return []

    except Exception as e:
        print(f"[Gateway Error] Falha de conexão: {e}")
        return []


async def fetch_capabilities(user: UserClaims, lang: str = "en") -> Dict[str, Any]:
    """
    Busca a topologia completa (nodes + services + modes) do config-service.
    """
    client = HTTPClientManager.get_client()
    url = f"{settings.CONFIG_SERVICE_URL}/v1/topology/menu"

    try:
        headers = _internal_user_headers(user)
        headers["Accept-Language"] = lang
        
        # Busca a topologia
        topo_response = await client.get(url, headers=headers)
        if topo_response.status_code == 200:
            return topo_response.json()

        print(f"[Gateway Warning] Erro {response.status_code} ao buscar capacidades")
        return {}

    except Exception as e:
        print(f"[Gateway Error] Falha ao buscar capacidades: {e}")
        return {}


async def aggregate_fleets(
    subscriptions: List[Subscription], user: UserClaims
) -> Dict[str, Any]:
    """
    Função Principal (BFF):
    1. Recebe N intenções.
    2. Busca todas em paralelo.
    3. Funde os resultados em um único GeoJSON.
    """
    if not subscriptions:
        return {"type": "FeatureCollection", "features": []}

    tasks = [fetch_fleet_data(sub, user) for sub in subscriptions]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    all_features = []
    for res in results:
        if isinstance(res, list):
            all_features.extend(res)

    return {"type": "FeatureCollection", "features": all_features}
