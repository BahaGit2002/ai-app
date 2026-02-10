from datetime import datetime

from pydantic import BaseModel, ConfigDict
from typing import Optional, List
from .role import RoleResponse


class UserUpdate(BaseModel):
    """Schema for updating user data."""
    email: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    middle_name: Optional[str] = None
    about: Optional[str] = None
    phone: Optional[str] = None
    is_active: Optional[bool] = None

    class Config:
        from_attributes = True


class UserBalanceResponse(BaseModel):
    """Schema for representing a user balance."""
    tokens: int
    has_unlimited: bool

    model_config = ConfigDict(from_attributes=True)


class UserProfileResponse(BaseModel):
    """Schema for representing a user profile."""
    email: str
    id: int
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    middle_name: Optional[str] = None
    about: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    professional_summary: Optional[str] = None
    current_role: Optional[str] = None
    years_of_experience: Optional[int] = None
    skills: Optional[List[str]] = None
    career_objectives: Optional[str] = None
    role: RoleResponse
    balance: UserBalanceResponse
    google_connected: Optional[bool] = False
    linkedin_connected: Optional[bool] = False

    model_config = ConfigDict(from_attributes=True)


class UpdateProfileRequest(BaseModel):
    """Schema for updating a user's profile."""
    email: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    middle_name: Optional[str] = None
    about: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None

    class Config:
        from_attributes = True


class ProfessionalBioUpdate(BaseModel):
    """Schema for updating a user's professional biography."""
    professional_summary: Optional[str] = None
    current_role: Optional[str] = None
    years_of_experience: Optional[int] = None
    skills: Optional[List[str]] = None
    career_objectives: Optional[str] = None

    class Config:
        from_attributes = True


class SpendTokensRequest(BaseModel):
    """ Schema for spending tokens."""
    amount: int


class UserSessionResponse(BaseModel):
    """Schema for representing a user session."""
    session_id: str
    device_info: Optional[str] = None
    last_activity: datetime
    created_at: datetime

    class Config:
        from_attributes = True
