"""FastAPI dependencies: business preconditions (e.g. active model configuration)."""

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.ai_runtime import AiRuntimeSettings
from app.shared.ai_runtime_loader import (
    AiRuntimeNotConfigured,
    load_ai_runtime_for_user,
)


def _require_active_ai_runtime(db: Session, user_id: int) -> AiRuntimeSettings:
    try:
        return load_ai_runtime_for_user(db, user_id)
    except AiRuntimeNotConfigured as e:
        raise HTTPException(status_code=400, detail=e.detail) from e


def require_active_ai_runtime(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AiRuntimeSettings:
    """
    Authenticated JWT user: must have at least one saved and active configuration
    under model settings before using chat, document embedding, retrieval test,
    RAG evaluation execution, etc.
    """
    return _require_active_ai_runtime(db, current_user.id)