from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List


class EndpointResponse(BaseModel):
    id: int
    endpoint_path: str
    method: str
    roles: Optional[str] = None
    description: Optional[str] = None
    updated_at: datetime

    class Config:
        from_attributes = True


class EndpointListResponse(BaseModel):
    total: int
    endpoints: List[EndpointResponse]


class PermissionUpdateRequest(BaseModel):
    path: str
    method: str
    roles: str
    allowed: bool
