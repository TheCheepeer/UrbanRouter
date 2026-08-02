from sqlalchemy import Column, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB

from .base import Base


class ConfigService(Base):
    __tablename__ = "config_services"

    id = Column(String, primary_key=True, index=True)
    node_id = Column(String, ForeignKey("config_nodes.id"), nullable=False, index=True)
    mode = Column(String, nullable=False)
    handler = Column(String, nullable=False)
    url = Column(String, nullable=True)
    config_metadata = Column("metadata", JSONB, nullable=True)
