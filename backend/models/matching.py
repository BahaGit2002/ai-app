from sqlalchemy import Column, Integer, JSON, ForeignKey, Float, DateTime, func
from sqlalchemy.orm import relationship

from db.database import Base


class Matching(Base):
    __tablename__ = "matchings"

    id = Column(Integer, primary_key=True)
    user_id = Column(
        Integer,
        ForeignKey("user.id", ondelete="CASCADE"),
        nullable=False
    )
    resume_id = Column(
        Integer,
        ForeignKey("resume.id", ondelete="CASCADE"),
        nullable=False
    )

    vacancy_id = Column(
        Integer,
        ForeignKey("vacancies.id", ondelete="CASCADE"),
        nullable=False
    )

    skills_match_count = Column(Integer, nullable=False, default=0)
    resume_vacancy_match_count = Column(Integer, nullable=False, default=0)
    final_score = Column(Float, nullable=False)

    match_data = Column(JSON, nullable=False)
    adapted_resume_data = Column(JSON, nullable=True)
    review_data = Column(JSON, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    # relationship
    resume = relationship("Resume", back_populates="matchings")
    vacancy = relationship("Vacancy", back_populates="matchings")
