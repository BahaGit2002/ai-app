from datetime import datetime
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field, ConfigDict

from schemas.resume import ResumeResponse


class SkillsAnalysisLLM(BaseModel):
    normalized_must_have: List[str] = Field(default_factory=list)
    normalized_nice_to_have: List[str] = Field(default_factory=list)
    normalized_resume_skills: List[str] = Field(default_factory=list)
    matched_must: List[str] = Field(default_factory=list)
    missing_must: List[str] = Field(default_factory=list)
    matched_nice: List[str] = Field(default_factory=list)
    missing_nice: List[str] = Field(default_factory=list)


class ExperienceEvaluationLLM(BaseModel):
    relevance_score: int = Field(
        ..., ge=0, le=100, description="Оценка от 0 до 100"
    )
    explanation: str


class MatchReportResponse(BaseModel):
    resume_id: int
    vacancy_id: int
    final_score: float
    matching_score: float
    experience_score: float
    decision: str
    matching_summary: str
    strengths: List[str]
    weaknesses: List[str]
    suggested_actions: List[str]
    detailed_matching: SkillsAnalysisLLM


class MatchingCreate(BaseModel):
    user_id: int
    resume_id: int
    vacancy_id: int

    skills_match_count: int
    resume_vacancy_match_count: int

    final_score: float
    match_data: Dict[str, Any]


class MatchingResumeResponse(BaseModel):
    match_id: int
    resume: ResumeResponse

    class Config:
        from_attributes = True


class MatchingResponse(BaseModel):
    id: int
    user_id: int
    resume_id: int
    vacancy_id: int

    skills_match_count: int
    resume_vacancy_match_count: int
    final_score: float

    match_data: Dict[str, Any]
    review_data: Optional[Dict[str, Any]] = None
    adapted_resume_data: Optional[Dict[str, Any]] = None

    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MatchingAnalyzeRequest(BaseModel):
    resume_data: Dict[str, Any]
    vacancy_data: Dict[str, Any]


class MatchingAnalyzeResponse(BaseModel):
    vacancy_position: Optional[str]
    summary: Dict[str, Any]
    detailed_matching: Dict[str, Any]
    experience_evaluation: Optional[Dict[str, Any]]
    recommendations: List[str]


class MatchingSaveRequest(BaseModel):
    resume_id: int
    vacancy_id: int
    report: Dict[str, Any]


class ResumeAnalyzeRequest(BaseModel):
    resume_data: Dict[str, Any]
    vacancy_data: Dict[str, Any]
    match_data: Dict[str, Any]


class AdaptedResumePayload(BaseModel):
    review_data: Dict[str, Any] = Field(
        ...,
        description="AI review data"
    )


class HallucinationAnalyzeRequest(BaseModel):
    adapted_resume: Dict[str, Any] = Field(
        ...,
        description="AI generated resume"
    )
    resume_data: Dict[str, Any] = Field(
        ...,
        description="Original resume data"
    )


class CleanedResumePayload(BaseModel):
    cleaned_resume: Dict[str, Any] = Field(
        ...,
        description="Resume after hallucination cleaning"
    )


class SaveResponse(BaseModel):
    match_id: int
    saved: bool = True


class AdaptedResumeResponse(BaseModel):
    match_id: int
    resume: Dict[str, Any]


class HallucinationPreviewResponse(BaseModel):
    has_hallucinations: bool
    confidence_score: float
    flagged_items: List[Any]
    cleaned_resume: Dict[str, Any] | None
    audit_result: Dict[str, Any]
