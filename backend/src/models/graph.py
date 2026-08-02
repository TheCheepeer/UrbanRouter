from sqlalchemy import Column, Integer, String, Float, ForeignKey
from sqlalchemy.orm import relationship
from geoalchemy2 import Geometry
from src.core.db import Base

class Vertex(Base):
    """
    Represents a station or node in the transport network.
    """
    __tablename__ = "vertices"

    id = Column(Integer, primary_key=True, index=True)
    proposal_id = Column(Integer, ForeignKey("proposals.id"), nullable=False)
    name = Column(String, nullable=True)
    geom = Column(Geometry('POINT', srid=4326), nullable=False)

    proposal = relationship("Proposal", back_populates="vertices")
    
    # Relationships for edges (outgoing and incoming edges from this vertex)
    edges_out = relationship("Edge", foreign_keys="[Edge.source_id]", back_populates="source")
    edges_in = relationship("Edge", foreign_keys="[Edge.target_id]", back_populates="target")


class Edge(Base):
    """
    Represents the trace/line (edge) connecting two vertices.
    """
    __tablename__ = "edges"

    id = Column(Integer, primary_key=True, index=True)
    proposal_id = Column(Integer, ForeignKey("proposals.id"), nullable=False)
    source_id = Column(Integer, ForeignKey("vertices.id"), nullable=False)
    target_id = Column(Integer, ForeignKey("vertices.id"), nullable=False)
    
    # Optional geometry for the full line (LINESTRING) if the trace is not a straight line
    geom = Column(Geometry('LINESTRING', srid=4326), nullable=True)
    
    modal_type = Column(String, nullable=False)  # e.g.: "metro", "brt", "bus"
    distance = Column(Float, nullable=True)      # weight (distance or time)

    proposal = relationship("Proposal", back_populates="edges")
    source = relationship("Vertex", foreign_keys=[source_id], back_populates="edges_out")
    target = relationship("Vertex", foreign_keys=[target_id], back_populates="edges_in")
