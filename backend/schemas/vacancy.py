from pydantic import BaseModel
from datetime import datetime
from typing import Optional, Dict, Any

from models.vacancy import VacancySourceType


class VacancyCreate(BaseModel):
    title: Optional[str] = "Vacancy"
    description: Optional[str] = None
    source_type: VacancySourceType
    processed_data: Dict[str, Any]


class VacancyUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    processed_data: Optional[Dict[str, Any]] = None


class VacancyResponse(BaseModel):
    id: int
    title: str
    description: Optional[str]
    source_type: VacancySourceType
    processed_data: Optional[Dict[str, Any]]
    user_id: int
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True
