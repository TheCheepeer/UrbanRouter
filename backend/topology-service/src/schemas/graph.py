from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

class VertexBase(BaseModel):
    name: Optional[str] = None
    # Receives simplified GeoJSON for creation
    lat: float
    lng: float

class VertexCreate(VertexBase):
    proposal_id: int

class VertexResponse(VertexBase):
    id: int
    proposal_id: int

    class Config:
        from_attributes = True

class EdgeBase(BaseModel):
    modal_type: str
    distance: Optional[float] = None

class EdgeCreate(EdgeBase):
    proposal_id: int
    source_id: int
    target_id: int

class EdgeResponse(EdgeBase):
    id: int
    proposal_id: int
    source_id: int
    target_id: int

    class Config:
        from_attributes = True

class ProposalBase(BaseModel):
    title: str
    description: Optional[str] = None

class ProposalCreate(ProposalBase):
    pass

class ProposalResponse(ProposalBase):
    id: int
    user_id: int
    created_at: datetime
    vertices: List[VertexResponse] = []
    edges: List[EdgeResponse] = []

    class Config:
        from_attributes = True
