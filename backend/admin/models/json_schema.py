from sqlalchemy import (
    Column, Integer, String, Text, JSON, DateTime,
    ForeignKey, Boolean
)
from sqlalchemy.orm import relationship
from datetime import datetime
from db.database import Base


class JsonSchema(Base):
    """JSON schema model."""
    __tablename__ = "json_schemas"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, index=True, unique=True)
    title = Column(String(200), nullable=False)
    content = Column(JSON, nullable=False)
    description = Column(Text)

    # Версионирование
    version = Column(String(20), default="1.0.0", nullable=False)
    is_current = Column(Boolean, default=True, index=True)
    previous_version_id = Column(Integer, ForeignKey("json_schemas.id"))

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    previous_version = relationship("JsonSchema", remote_side=[id])
    prompt_schemas = relationship("PromptSchema", back_populates="schema")
