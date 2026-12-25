"""
Knowledge base API (metadata CRUD)
==================================
Create, list, detail, update, delete KB metadata.
Documents, processing, retrieval tests: see routes_documents.
"""

from typing import Any, List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import require_active_ai_runtime
from app.core.exceptions import ResourceNotFoundError
from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.ai_runtime import AiRuntimeSettings
from app.schemas.knowledge import (
    KnowledgeBaseCreate,
    KnowledgeBaseResponse,
    KnowledgeBaseUpdate,
)
from app.modules.knowledge import (
    create_knowledge_base,
    delete_knowledge_base,
    get_knowledge_base_detail,
    list_knowledge_bases,
    update_knowledge_base,
)

router = APIRouter()


@router.post("", response_model=KnowledgeBaseResponse)
def create_kb_endpoint(
    *,
    db: Session = Depends(get_db),
    kb_in: KnowledgeBaseCreate,
    current_user: User = Depends(get_current_user),
) -> Any:
    """Create a new knowledge base."""
    return create_knowledge_base(db, current_user.id, kb_in)


@router.get("", response_model=List[KnowledgeBaseResponse])
def list_kb_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    skip: int = 0,
    limit: int = 100,
) -> Any:
    """List user's knowledge bases (paginated)."""
    return list_knowledge_bases(db, current_user.id, skip=skip, limit=limit)


@router.get("/{kb_id}", response_model=KnowledgeBaseResponse)
def get_kb_endpoint(
    *,
    db: Session = Depends(get_db),
    kb_id: int,
    current_user: User = Depends(get_current_user),
) -> Any:
    """KB detail including pending upload summary."""
    try:
        return get_knowledge_base_detail(db, kb_id, current_user.id)
    except ResourceNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.detail) from e


@router.put("/{kb_id}", response_model=KnowledgeBaseResponse)
def update_kb_endpoint(
    *,
    db: Session = Depends(get_db),
    kb_id: int,
    kb_in: KnowledgeBaseUpdate,
    current_user: User = Depends(get_current_user),
) -> Any:
    """Update knowledge base metadata."""
    try:
        return update_knowledge_base(db, kb_id, current_user.id, kb_in)
    except ResourceNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.detail) from e


@router.delete("/{kb_id}")
async def delete_kb_endpoint(
    *,
    db: Session = Depends(get_db),
    kb_id: int,
    current_user: User = Depends(get_current_user),
    _rt: AiRuntimeSettings = Depends(require_active_ai_runtime),
) -> Any:
    """Delete KB and associated vectors, object storage, and DB rows."""
    try:
        return delete_knowledge_base(db, current_user.id, kb_id, _rt)
    except ResourceNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.detail) from e
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to delete knowledge base: {str(e)}"
        ) from e