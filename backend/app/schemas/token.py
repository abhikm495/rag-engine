"""
Token Pydantic models
=====================
JWT login request/response shapes.
"""

from pydantic import BaseModel
from typing import Optional


class Token(BaseModel):
    """Login success: access_token and token_type."""

    access_token: str
    token_type: str


class TokenPayload(BaseModel):
    """Decoded JWT payload."""

    sub: Optional[int] = None