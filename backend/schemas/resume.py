from pydantic import BaseModel
from datetime import datetime
from typing import Optional, Dict, Any, List, Literal


class ResumeCreate(BaseModel):
    """Schema for creating a new resume."""
    title: str
    layout_id: int
    data: Dict[str, Any]

    class Config:
        from_attributes = True


class ResumeCreateAdmin(ResumeCreate):
    """Admin schema for creating a resume for any user."""
    user_id: int


class ResumeUpdate(BaseModel):
    """Schema for updating resume data."""
    title: str | None = None
    layout_id: int | None = None
    data: Dict[str, Any] | None = None

    class Config:
        from_attributes = True


class ResumeResponse(BaseModel):
    """Schema for representing a resume."""
    id: int
    title: str
    created_at: datetime
    updated_at: datetime
    layout_id: int
    data: Dict[str, Any]

    class Config:
        from_attributes = True


class ResumePaginatedResponse(BaseModel):
    """Schema for representing a paginated list of resumes."""
    total: int
    pages: int
    current_page: int
    per_page: int
    resumes: List[ResumeResponse]

    class Config:
        from_attributes = True


class ResumeAIRequest(BaseModel):
    """Schema for sending resume JSON to AI processing."""
    resume_data: Dict[str, Any]
    mode: Literal["correct", "magic"] = "correct"


class ResumeAIResponse(BaseModel):
    """Schema for AI-processed resume JSON response."""
    data: Dict[str, Any]
    message: str
    status: int

    class Config:
        from_attributes = True
