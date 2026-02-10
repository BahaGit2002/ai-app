from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field, field_validator
from enum import Enum


class PromptVersionStatus(str, Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    DEPRECATED = "deprecated"


# ===== REQUEST SCHEMAS =====
class PromptBase(BaseModel):
    name: str = Field(..., max_length=100, description="Уникальное имя промпта (SKILLS_MATCHING)")
    title: str = Field(..., max_length=200, description="Человекочитаемое название")
    content: str = Field(..., description="Текст промпта")
    description: Optional[str] = Field(None, description="Описание использования")
    module_name: Optional[str] = Field(None, max_length=100, description="Модуль, использующий промпт")
    meta: Dict[str, Any] = Field(default_factory=dict, description="Параметры OpenAI")
    temperature: float = Field(0.0, ge=0.0, le=2.0, description="Температура для OpenAI")
    model: str = Field("gpt-4o-mini", max_length=50, description="Модель OpenAI")

    @field_validator('name')
    @classmethod
    def name_uppercase(cls, v: str) -> str:
        return v.upper()


class PromptCreate(PromptBase):
    version: str = Field("1.0.0", max_length=20, description="Версия семантического версионирования")
    make_current: bool = Field(True, description="Сделать эту версию текущей")


class PromptUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=200)
    content: Optional[str] = Field(None)
    description: Optional[str] = Field(None)
    meta: Optional[Dict[str, Any]] = Field(None)
    is_current: Optional[bool] = Field(None)
    temperature: Optional[float] = Field(None, ge=0.0, le=2.0)
    model: Optional[str] = Field(None, max_length=50)


class PromptCreateVersion(PromptBase):
    new_version: str = Field(..., max_length=20, description="Новая версия (1.1.0, 2.0.0 и т.д.)")
    make_current: bool = Field(True, description="Сделать эту версию текущей")


# ===== RESPONSE SCHEMAS =====
class PromptVersionInfo(BaseModel):
    id: int
    version: str
    is_current: bool
    created_at: datetime
    usage_count: int

    class Config:
        from_attributes = True


class PromptResponse(PromptBase):
    id: int
    version: str
    is_current: bool
    total_tokens_used: int
    usage_count: int
    created_at: datetime
    updated_at: datetime
    previous_version_id: Optional[int]

    class Config:
        from_attributes = True


class PromptWithVersionsResponse(PromptResponse):
    versions: List[PromptVersionInfo] = Field(default_factory=list)
    previous_version: Optional["PromptResponse"] = None


class PromptListResponse(BaseModel):
    items: List[PromptResponse]
    total: int
    page: int
    size: int