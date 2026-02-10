from pydantic import BaseModel
from typing import Optional, Dict, Any, List


class AddTransactionRequest(BaseModel):
    """Schema for adding a new transaction."""
    amount: int
    transaction_type: str


class ParseRequest(BaseModel):
    """Schema for parsing a resume."""
    text: Optional[str] = None
    fields: List[str]


class ErrorResponse(BaseModel):
    """Schema for error response."""
    code: int
    message: str


class ParseResponse(BaseModel):
    """Schema for parsing a resume."""
    data: Optional[Dict[str, Any]] = None
    message: Optional[str] = None
    status: Optional[int] = None
    error: Optional[ErrorResponse] = None
