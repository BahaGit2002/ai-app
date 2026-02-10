from pydantic import BaseModel, ConfigDict
from typing import Optional


class RoleCreate(BaseModel):
    """Schema for creating a new role."""
    name: str
    description: Optional[str] = None
    parent_id: Optional[int] = None

    class Config:
        from_attributes = True


class RoleUpdate(BaseModel):
    """Schema for updating a role."""
    name: Optional[str] = None
    description: Optional[str] = None
    parent_id: Optional[int] = None

    class Config:
        from_attributes = True


class RoleResponse(BaseModel):
    """Schema for representing a role."""
    id: int
    name: str
    description: Optional[str] = None
    parent_id: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)
