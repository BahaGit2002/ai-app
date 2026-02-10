import re
from pydantic import BaseModel, field_validator
from typing import Optional
from datetime import datetime


class GoogleAuthResponse(BaseModel):
    """Schema for Google OAuth response."""
    message: str
    access_token: str


class GoogleAuthUpdate(BaseModel):
    """Schema for updating Google OAuth credentials."""
    client_id: str
    client_secret: str


class RegisterRequest(BaseModel):
    """Schema for registering a new user."""
    email: str
    password: str
    confirmPassword: str
    first_name: str
    last_name: str
    middle_name: str | None = None
    about: str
    phone: str

    @field_validator('password')
    @classmethod
    def validate_password_strength(cls, v):
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters long')
        if len(v) > 32:
            raise ValueError('Password must be at most 32 characters long')
        if not re.search(r'[A-ZА-Я]', v):
            raise ValueError('Password must contain at least one uppercase letter')
        if not re.search(r'[a-zа-я]', v):
            raise ValueError('Password must contain at least one lowercase letter')
        if not re.search(r'\d', v):
            raise ValueError('Password must contain at least one digit')
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', v):
            raise ValueError('Password must contain at least one special character')
        return v


class LoginRequest(BaseModel):
    """Schema for logging in a user."""
    email: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class ChangePasswordRequest(BaseModel):
    """Schema for changing a user's password."""
    currentPassword: str
    newPassword: str
    confirmNewPassword: str

    @field_validator('newPassword')
    @classmethod
    def validate_password_strength(cls, v):
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters long')
        if len(v) > 32:
            raise ValueError('Password must be at most 32 characters long')
        if not re.search(r'[A-ZА-Я]', v):
            raise ValueError('Password must contain at least one uppercase letter')
        if not re.search(r'[a-zа-я]', v):
            raise ValueError('Password must contain at least one lowercase letter')
        if not re.search(r'\d', v):
            raise ValueError('Password must contain at least one digit')
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', v):
            raise ValueError('Password must contain at least one special character')
        return v


class ResetProfileRequest(BaseModel):
    """Schema for resetting profile data with password confirmation."""
    currentPassword: str
