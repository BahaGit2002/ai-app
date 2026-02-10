from pydantic import BaseModel
from typing import Optional, List


class PromptResponse(BaseModel):
    """Schema for prompt file response"""
    filename: str
    content: str
    filepath: str


class PromptsListResponse(BaseModel):
    """Schema for list of prompts response"""
    prompts: List[PromptResponse]


class PromptCreate(BaseModel):
    """Schema for creating a prompt file"""
    filename: str
    content: str
    description: Optional[str] = None
