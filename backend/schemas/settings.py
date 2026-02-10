from pydantic import BaseModel
from typing import Optional, List, Literal


class SettingsUpdate(BaseModel):
    """Schema for updating application settings."""
    app_name: Optional[str] = None
    initial_tokens: Optional[int] = None
    default_resume_title: Optional[str] = None
    default_resume_content: Optional[str] = None
    google_auth_key: Optional[str] = None

    class Config:
        from_attributes = True


class SettingsReset(BaseModel):
    """Schema for resetting specific settings fields to Config values."""
    fields: List[Literal[
        "app_name",
        "initial_tokens",
        "default_resume_title",
        "default_resume_content",
        "google_auth_key"
    ]]

    class Config:
        from_attributes = True