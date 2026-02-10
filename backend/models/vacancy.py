import enum

from sqlalchemy import (
    Column, Integer, String, DateTime, Text, ForeignKey,
    Enum,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from sqlalchemy.dialects.postgresql import JSONB

from db.database import Base


class VacancySourceType(enum.Enum):
    TEXT = "text"
    PDF = "pdf"
    URL = "url"


class Vacancy(Base):
    """
    Модель вакансии

    title - пользовательское название вакансии
    description - пользовательское описание вакансии
    source_type - тип источника вакансии

    processed_data - обработанные данные вакансии
    """
    __tablename__ = "vacancies"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    title = Column(String, nullable=False, default="Vacancy")
    description = Column(Text, nullable=True)

    source_type = Column(Enum(VacancySourceType), nullable=False)
    processed_data = Column(JSONB, nullable=True)

    user_id = Column(Integer, ForeignKey("user.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    matchings = relationship(
        "Matching", back_populates="vacancy", cascade="all, delete-orphan"
    )
