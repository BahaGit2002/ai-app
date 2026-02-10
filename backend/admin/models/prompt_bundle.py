from sqlalchemy import (
    Column, Integer, String, Text, DateTime, ForeignKey,
    Boolean,
)
from sqlalchemy.orm import relationship
from datetime import datetime

from db.database import Base


class PromptBundle(Base):
    """Bundle of prompts"""
    __tablename__ = "prompt_bundles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    description = Column(Text)

    prompt_id = Column(Integer, ForeignKey("prompts.id"), nullable=False)
    module_name = Column(String(100), index=True)
    weight = Column(Integer, default=100)
    is_active = Column(Boolean, default=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    prompt = relationship("Prompt", back_populates="bundles")
    prompt_schemas = relationship(
        "PromptSchema",
        back_populates="bundle",
        cascade="all, delete-orphan",
        order_by="PromptSchema.order"
    )
