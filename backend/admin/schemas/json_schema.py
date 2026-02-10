from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, field_validator, ConfigDict


class JsonSchemaBase(BaseModel):
    name: str = Field(..., max_length=100, description="Уникальное имя схемы")
    title: str = Field(..., max_length=200, description="Название схемы")
    content: Dict[str, Any] = Field(..., description="JSON схема")
    description: Optional[str] = Field(None)

    @field_validator('content')
    @classmethod
    def validate_json_schema(cls, v: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(v, dict):
            raise ValueError("JSON схема должна быть словарем")
        return v

    @field_validator('name')
    @classmethod
    def name_uppercase(cls, v: str) -> str:
        return v.upper()


class JsonSchemaCreate(JsonSchemaBase):
    version: str = Field("1.0.0", max_length=20)


class JsonSchemaUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=200)
    content: Optional[Dict[str, Any]] = Field(None)
    description: Optional[str] = Field(None)
    is_current: Optional[bool] = Field(None)


class JsonSchemaResponse(JsonSchemaBase):
    id: int
    version: str
    is_current: bool
    created_at: datetime
    updated_at: datetime
    previous_version_id: Optional[int]

    model_config = ConfigDict(from_attributes=True)
