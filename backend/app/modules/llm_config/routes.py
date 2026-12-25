"""
User LLM / embedding settings: multiple profiles in DB with one active.
"""

from typing import Any

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.errors import http_exception_from_service
from app.core.exceptions import AppServiceError
from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.llm_embedding_config import (
    LlmEmbeddingConfigCreate,
    LlmEmbeddingConfigListResponse,
    LlmEmbeddingConfigOut,
    LlmEmbeddingConfigUpdate,
)
from app.modules.llm_config import service as llm_cfg_svc

router = APIRouter()


@router.get("", response_model=LlmEmbeddingConfigListResponse)
def list_configs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """List all profiles for the user and the active id."""
    return llm_cfg_svc.list_configs(db, current_user)


@router.post("", response_model=LlmEmbeddingConfigOut)
def create_config(
    *,
    db: Session = Depends(get_db),
    body: LlmEmbeddingConfigCreate,
    current_user: User = Depends(get_current_user),
) -> Any:
    """Create profile; auto-activate if none was active."""
    try:
        return llm_cfg_svc.create_config(db, current_user, body)
    except AppServiceError as e:
        raise http_exception_from_service(e) from e


@router.put("/{config_id}", response_model=LlmEmbeddingConfigOut)
def update_config(
    *,
    db: Session = Depends(get_db),
    config_id: int,
    body: LlmEmbeddingConfigUpdate,
    current_user: User = Depends(get_current_user),
) -> Any:
    """Update name or config JSON."""
    try:
        return llm_cfg_svc.update_config(db, current_user, config_id, body)
    except AppServiceError as e:
        raise http_exception_from_service(e) from e


@router.post("/{config_id}/activate", response_model=LlmEmbeddingConfigOut)
def activate_config(
    *,
    db: Session = Depends(get_db),
    config_id: int,
    current_user: User = Depends(get_current_user),
) -> Any:
    """Set as the user's active model configuration."""
    try:
        return llm_cfg_svc.activate_config(db, current_user, config_id)
    except AppServiceError as e:
        raise http_exception_from_service(e) from e


@router.delete("/{config_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_config(
    *,
    db: Session = Depends(get_db),
    config_id: int,
    current_user: User = Depends(get_current_user),
) -> None:
    """Delete profile; clear active pointer if it was active."""
    try:
        llm_cfg_svc.delete_config(db, current_user, config_id)
    except AppServiceError as e:
        raise http_exception_from_service(e) from e