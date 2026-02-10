from sqlalchemy import (
    Column, Integer, String, DateTime, func, Enum, UniqueConstraint,
    Text,
)
from sqlalchemy.orm import relationship

from db.database import Base
from core.enums import HTTPMethod


class Endpoint(Base):
    __tablename__ = "endpoints"

    id = Column(Integer, primary_key=True)
    endpoint_path = Column(String(255), nullable=False)
    method = Column(Enum(HTTPMethod), nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        UniqueConstraint('endpoint_path', 'method', name='uq_endpoint_path_method'),
    )

    roles = relationship(
        "Role",
        secondary="role_endpoints",
        back_populates="endpoints",
        overlaps="role_endpoints,roles,endpoint"
    )

    role_endpoints = relationship(
        "RoleEndpoint",
        back_populates="endpoint",
        overlaps="roles,endpoints,role"
    )
