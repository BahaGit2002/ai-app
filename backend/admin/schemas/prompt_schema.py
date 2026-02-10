from typing import Optional
from pydantic import BaseModel, Field


class PromptSchemaBase(BaseModel):
    order: int = Field(0, ge=0, description="Порядок применения схемы")
    is_required: bool = Field(True, description="Обязательна ли схема")


class PromptSchemaCreate(PromptSchemaBase):
    bundle_id: int
    schema_id: int


class PromptSchemaUpdate(BaseModel):
    order: Optional[int] = Field(None, ge=0)
    is_required: Optional[bool] = Field(None)


class PromptSchemaResponse(PromptSchemaBase):
    id: int
    bundle_id: int
    schema_id: int
    schema_name: str
    schema_title: str

    class Config:
        from_attributes = True