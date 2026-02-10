from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List


class LayoutCreate(BaseModel):
    """Schema for creating HTML layouts."""
    name: str
    html_content: str
    description: Optional[str] = None
    preview_image: Optional[str] = None

    class Config:
        from_attributes = True


class LayoutResponse(BaseModel):
    """Schema for layout response."""
    id: int
    name: str
    html_content: str
    description: Optional[str] = None
    preview_image: Optional[str] = None
    user_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class LayoutListItem(BaseModel):
    id: int
    name: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class LayoutListResponse(BaseModel):
    total: int
    items: List[LayoutListItem]


class LayoutUpdate(BaseModel):
    """Schema for updating layout data."""
    name: Optional[str] = None
    html_content: Optional[str] = None
    preview_image: Optional[str] = None
    description: Optional[str] = None

    class Config:
        from_attributes = True
