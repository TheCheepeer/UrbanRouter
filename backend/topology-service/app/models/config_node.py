from sqlalchemy import Column, Float, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB

from .base import Base


class ConfigNode(Base):
    __tablename__ = "config_nodes"

    id = Column(String, primary_key=True, index=True)
    parent_id = Column(String, ForeignKey("config_nodes.id"), nullable=True)
    type = Column(String, nullable=False)
    display_name = Column(String, nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    zoom = Column(Float, nullable=True)
    config_metadata = Column("metadata", JSONB, nullable=True)
