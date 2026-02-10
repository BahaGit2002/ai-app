from sqlalchemy import (
    Column, Integer, String, Text, DateTime, ForeignKey,
    Boolean, JSON, Float
)
from sqlalchemy.orm import relationship
from datetime import datetime

from db.database import Base


class Prompt(Base):
    """Prompt model."""
    __tablename__ = "prompts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, index=True, unique=True)
    title = Column(String(200), nullable=False)
    content = Column(Text, nullable=False)
    description = Column(Text)
    module_name = Column(String(100), index=True)

    # Версионирование
    version = Column(String(20), default="1.0.0", nullable=False)
    is_current = Column(Boolean, default=True, index=True)
    previous_version_id = Column(Integer, ForeignKey("prompts.id"))

    meta = Column("metadata", JSON, default=dict)
    total_tokens_used = Column(Integer, default=0)
    usage_count = Column(Integer, default=0)

    # Параметры OpenAI
    temperature = Column(Float, default=0.0)
    model = Column(String(50), default="gpt-4o-mini")

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    previous_version = relationship("Prompt", remote_side=[id])
    bundles = relationship("PromptBundle", back_populates="prompt")
