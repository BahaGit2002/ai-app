from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, field_validator, ConfigDict


class PromptBundleBase(BaseModel):
    name: str = Field(..., max_length=100, description="Название бандла")
    description: Optional[str] = Field(None)
    module_name: str = Field(..., max_length=100, description="Для какого модуля")
    weight: int = Field(100, ge=0, le=100, description="Вес для A/B тестирования")


class PromptBundleCreate(PromptBundleBase):
    prompt_id: int = Field(..., description="ID промпта")
    schema_ids: List[int] = Field(default_factory=list, description="ID схем в порядке применения")


class PromptBundleUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = Field(None)
    weight: Optional[int] = Field(None, ge=0, le=100)


class BundleSchemaInfo(BaseModel):
    id: int
    name: str
    title: str
    order: int
    is_required: bool
    content: Optional[Any] = None

    class Config:
        from_attributes = True


class PromptBundleResponse(PromptBundleBase):
    id: int
    prompt_id: int
    prompt_name: str
    prompt_title: str
    schemas: List[BundleSchemaInfo] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ===== Sandbox тестирование БАНДЛОВ =====
class BundleTestRequest(BaseModel):
    """Запрос для тестирования БАНДЛА в Sandbox"""
    bundle_id: int = Field(..., description="ID бандла для тестирования")
    input_data: Dict[str, Any] = Field(..., description="Данные для подстановки в промпт")
    temperature: Optional[float] = Field(0.7, ge=0.0, le=2.0)
    model: Optional[str] = Field("gpt-4", max_length=50)
    validate_schema: bool = Field(True, description="Валидировать ли ответ по схеме")

    @field_validator('input_data')
    @classmethod
    def validate_input_data(cls, v: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(v, dict):
            raise ValueError("input_data должен быть словарем")
        return v


class BundleTestResponse(BaseModel):
    """Ответ от тестирования бандла"""
    success: bool
    raw_response: Optional[str] = Field(None, description="Сырой ответ от OpenAI")
    parsed_response: Optional[Dict[str, Any]] = Field(None, description="Распаршенный ответ")
    validation_errors: Optional[List[str]] = Field(default_factory=list, description="Ошибки валидации схемы")
    tokens_used: Optional[int] = Field(None, description="Количество использованных токенов")
    duration_ms: Optional[int] = Field(None, description="Время выполнения в мс")
    error_message: Optional[str] = Field(None)