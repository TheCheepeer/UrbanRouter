from typing import List, Optional

from pydantic import BaseModel, Field


class Subscription(BaseModel):
    """
    Representa um serviço que o usuário quer monitorar.
    Ex: { "region_id": "br-rj-rio_de_janeiro", "mode": "BUS" }
    """

    region_id: str = Field(..., description="ID da região (ex: br-rj-rio_de_janeiro)")
    mode: str = Field(..., description="Modo de transporte (ex: BUS, BRT, FERRY)")
    # Opcional: Se o usuário quiser filtrar linhas específicas
    lines: Optional[List[str]] = Field(
        default=None, description="Lista de linhas para filtrar"
    )


class AggregateRequest(BaseModel):
    """
    O Payload que o Frontend envia.
    Contém uma lista de assinaturas.
    """

    subscriptions: List[Subscription]
