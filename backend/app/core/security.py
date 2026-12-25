"""
Authentication and security
===========================
Security features for user authentication.

Overview:
  1. Password hashing and verification (bcrypt, salted, one-way)
  2. JWT issue and parse (HS256, sub=username, exp=expiry)
  3. Resolve current user from request (JWT, Authorization: Bearer <token>)

Flow:
  Login → bcrypt verify → issue JWT → subsequent requests carry token → decode for user
"""

from datetime import datetime, timedelta
from typing import Optional

import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models.user import User

# OAuth2 password flow token URL; Swagger UI gets an Authorize button
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Check plain password against bcrypt hash.

    Plain → bcrypt.checkpw → compare to stored hash.
    bcrypt: auto salt, slow by design, not reversible.
    """
    return bcrypt.checkpw(
        plain_password.encode("utf-8"), hashed_password.encode("utf-8")
    )


def get_password_hash(password: str) -> str:
    """
    Hash a plain password with bcrypt.

    Random salt each time; same password yields different hashes but verifies correctly.
    Never store plain passwords.
    """
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    Create a JWT access token.

    JWT: Header.Payload.Signature
    - Header: {"alg": "HS256", "typ": "JWT"}
    - Payload: {"sub": username, "exp": expiry timestamp}
    - Signature: HMAC-SHA256(Header.Payload, SECRET_KEY)
    """
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(
        to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM
    )
    return encoded_jwt


def get_current_user(
    db: Session = Depends(get_db), token: str = Depends(oauth2_scheme)
) -> User:
    """
    Resolve current user from JWT (dependency).

    Use: `current_user: User = Depends(get_current_user)` on routes.
    FastAPI reads Authorization: Bearer <token> and decodes it.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials; check that the token is valid and not expired",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        username: str = payload.get("sub")  # type: ignore
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = db.query(User).filter(User.username == username).first()
    if user is None:
        raise credentials_exception
    if not user.is_active:  # type: ignore
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User is not active",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user