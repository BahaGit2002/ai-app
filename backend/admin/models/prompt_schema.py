from sqlalchemy import Column, Integer, String, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from db.database import Base


class PromptSchema(Base):
    """Model for prompt schemas."""
    __tablename__ = "prompt_schemas"

    id = Column(Integer, primary_key=True, autoincrement=True)
    bundle_id = Column(
        Integer, ForeignKey("prompt_bundles.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    schema_id = Column(
        Integer, ForeignKey("json_schemas.id"), nullable=False, index=True
    )
    order = Column(Integer, default=0)
    is_required = Column(Boolean, default=True)

    bundle = relationship("PromptBundle", back_populates="prompt_schemas")
    schema = relationship("JsonSchema", back_populates="prompt_schemas")
