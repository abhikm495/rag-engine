"""
Account registration and login
==============================
OAuth2 password flow; raises domain errors mapped to HTTP status in routes.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any, Dict

from sqlalchemy.orm import Session

from app.core import security
from app.core.config import settings
from app.core.exceptions import BadRequestError, UnauthorizedError
from app.models.user import User
from app.modules.auth.repository import UserRepository
from app.schemas.user import UserCreate


def register_user(db: Session, user_in: UserCreate) -> User:
    """Register a new user; BadRequestError on email or username conflict."""
    repo = UserRepository(db)
    if repo.get_by_email(user_in.email):
        raise BadRequestError("A user with this email already exists.")
    if repo.get_by_username(user_in.username):
        raise BadRequestError("A user with this username already exists.")

    user = User(
        email=user_in.email,
        username=user_in.username,
        hashed_password=security.get_password_hash(user_in.password),
    )
    repo.add(user)
    db.commit()
    db.refresh(user)
    return user


def login_access_token(db: Session, username: str, password: str) -> Dict[str, Any]:
    """
    Validate credentials and issue JWT.
    On failure or inactive user, UnauthorizedError with generic message to avoid user enumeration.
    """
    repo = UserRepository(db)
    user = repo.get_by_username(username)
    if not user or not security.verify_password(password, user.hashed_password):
        raise UnauthorizedError("Incorrect username or password")
    if not user.is_active:
        raise UnauthorizedError("User is not active")

    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = security.create_access_token(
        data={"sub": user.username}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}