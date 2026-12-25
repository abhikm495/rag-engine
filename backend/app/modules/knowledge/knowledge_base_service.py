"""
Knowledge base CRUD
===================
Create, list, detail (incl. pending uploads), update, delete (MinIO / vectors / FK unlink / DB).
"""

from __future__ import annotations

import logging
from typing import Any, List

from minio.error import MinioException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import ResourceNotFoundError
from app.core.minio import get_minio_client
from app.models.knowledge import KnowledgeBase
from app.modules.knowledge.repository import KnowledgeRepository
from app.schemas.ai_runtime import AiRuntimeSettings
from app.schemas.knowledge import (
    KnowledgeBaseCreate,
    KnowledgeBaseResponse,
    KnowledgeBaseUpdate,
    PendingUploadTaskResponse,
)
from app.shared.ai_runtime_scope import ai_runtime_scope
from app.shared.embedding.embedding_factory import EmbeddingsFactory
from app.shared.vector_store import VectorStoreFactory

logger = logging.getLogger(__name__)


def create_knowledge_base(
    db: Session, user_id: int, kb_in: KnowledgeBaseCreate
) -> KnowledgeBase:
    """Create knowledge base and commit."""
    kb = KnowledgeBase(
        name=kb_in.name,
        description=kb_in.description,
        user_id=user_id,
        parent_child_chunking=kb_in.parent_child_chunking,
    )
    db.add(kb)
    db.commit()
    db.refresh(kb)
    logger.info("Knowledge base created name=%s user_id=%s", kb.name, user_id)
    return kb


def list_knowledge_bases(
    db: Session, user_id: int, skip: int = 0, limit: int = 100
) -> List[KnowledgeBase]:
    repo = KnowledgeRepository(db)
    return repo.list_owned_kbs(user_id, skip=skip, limit=limit)


def get_knowledge_base_detail(
    db: Session, kb_id: int, user_id: int
) -> KnowledgeBaseResponse:
    repo = KnowledgeRepository(db)
    kb = repo.get_kb_detail_loaded(kb_id, user_id)
    if not kb:
        raise ResourceNotFoundError("Knowledge base not found")

    pending_rows = repo.list_pending_upload_tasks_for_kb(kb_id)
    pending_list = [
        PendingUploadTaskResponse(
            task_id=t.id,
            status=t.status,
            file_name=(t.document_upload.file_name if t.document_upload else "?"),
            error_message=t.error_message,
        )
        for t in pending_rows
    ]
    data = KnowledgeBaseResponse.model_validate(kb)
    return data.model_copy(
        update={"pending_upload_tasks": pending_list}
    )


def update_knowledge_base(
    db: Session, kb_id: int, user_id: int, kb_in: KnowledgeBaseUpdate
) -> KnowledgeBase:
    repo = KnowledgeRepository(db)
    kb = repo.get_owned_kb(kb_id, user_id)
    if not kb:
        raise ResourceNotFoundError("Knowledge base not found")

    for field, value in kb_in.model_dump(exclude_unset=True).items():
        setattr(kb, field, value)
    db.add(kb)
    db.commit()
    db.refresh(kb)
    logger.info("Knowledge base updated user_id=%s name=%s", user_id, kb.name)
    return kb


def delete_knowledge_base(
    db: Session,
    user_id: int,
    kb_id: int,
    _rt: AiRuntimeSettings,
) -> dict:
    """
    Delete KB and external resources; return {\"message\": ...} optionally with warnings.
    Unexpected errors become HTTP 500 at the route.
    """
    repo = KnowledgeRepository(db)
    kb = repo.get_owned_kb(kb_id, user_id)
    if not kb:
        raise ResourceNotFoundError("Knowledge base not found")

    cleanup_errors: List[str] = []
    minio_client = get_minio_client()

    with ai_runtime_scope(db, user_id):
        embeddings = EmbeddingsFactory.create()
        vector_store = VectorStoreFactory.create(
            collection_name=f"kb_{kb_id}",
            embedding_function=embeddings,
        )

    try:
        try:
            objects = minio_client.list_objects(
                settings.MINIO_BUCKET_NAME, prefix=f"kb_{kb_id}/"
            )
            for obj in objects:
                minio_client.remove_object(settings.MINIO_BUCKET_NAME, obj.object_name)
            logger.info("Cleaned MinIO files for kb %s", kb_id)
        except MinioException as e:
            cleanup_errors.append(f"Failed to clean MinIO files: {str(e)}")
            logger.error("kb %s MinIO cleanup error: %s", kb_id, e)

        try:
            vector_store.delete_collection()
            logger.info("Cleaned vector store for kb %s", kb_id)
        except Exception as e:
            cleanup_errors.append(f"Failed to clean vector store: {str(e)}")
            logger.error("kb %s vector store cleanup error: %s", kb_id, e)

        repo.unlink_kb_from_chats(kb_id)
        repo.nullify_evaluation_tasks_kb(kb_id)
        repo.delete_kb_row(kb)
        db.commit()

        if cleanup_errors:
            return {
                "message": "Knowledge base deleted with cleanup warnings",
                "warnings": cleanup_errors,
            }
        return {"message": "Knowledge base and associated resources deleted successfully"}
    except Exception as e:
        db.rollback()
        logger.error("Failed to delete knowledge base %s: %s", kb_id, e)
        raise