"""
User Pydantic models
====================
1. Create: plain password, hashed server-side
2. Response: no password field
"""

from pydantic import BaseModel, EmailStr, field_validator
from typing import Optional
from datetime import datetime


class UserBase(BaseModel):
    """
    Shared user fields for create/update:
    email, username, active flag, superuser flag.
    """

    email: EmailStr
    username: str
    is_active: bool = True
    is_superuser: bool = False


class UserCreate(UserBase):
    """
    Registration body with plain password (bcrypt-hashed before persist).
    """

    password: str

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        """Reject passwords shorter than 8 characters."""
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        return v


class UserUpdate(UserBase):
    """Update user; password optional."""

    password: Optional[str] = None


class UserResponse(UserBase):
    """User returned to client (no password)."""

    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True