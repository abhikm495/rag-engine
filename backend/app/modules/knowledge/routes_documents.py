"""
Knowledge base documents and retrieval helper API
======================
Upload, preview, process, poll, delete, cleanup, retrieval test.
Shares /knowledge-base prefix with knowledge_base routes.
"""

import logging
from typing import Any, Dict, List, Optional

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    Request,
    UploadFile,
)
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.api.deps import require_active_ai_runtime
from app.core.exceptions import BadRequestError, ResourceNotFoundError
from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.ai_runtime import AiRuntimeSettings
from app.schemas.knowledge import (
    BatchDeleteDocumentsRequest,
    ChunkDetailResponse,
    DocumentResponse,
    PreviewRequest,
    ProcessDocumentsRequest,
    TestRetrievalRequest,
)
from app.modules.knowledge.document_processor import PreviewResult
from app.models.knowledge import Document, DocumentChunk
from app.modules.knowledge.repository import KnowledgeRepository
from app.modules.knowledge import (
    batch_delete_documents,
    cleanup_temp_files,
    delete_one_document,
    get_document_detail,
    get_processing_tasks_status,
    kb_similarity_search,
    preview_kb_documents,
    replace_kb_document,
    submit_document_processing,
    upload_kb_documents,
)

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/{kb_id}/documents/upload")
async def upload_kb_documents_endpoint(
    kb_id: int,
    files: List[UploadFile],
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rt: AiRuntimeSettings = Depends(require_active_ai_runtime),
):
    """Multi-file upload to MinIO temp and DocumentUpload rows."""
    try:
        return await upload_kb_documents(
            db, current_user.id, kb_id, files, _rt
        )
    except ResourceNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.detail) from e


@router.post("/{kb_id}/documents/preview")
async def preview_kb_documents_endpoint(
    kb_id: int,
    preview_request: PreviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[int, PreviewResult]:
    """Preview chunks by document or upload id."""
    try:
        return await preview_kb_documents(
            db, current_user.id, kb_id, preview_request
        )
    except ResourceNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.detail) from e
    except BadRequestError as e:
        raise HTTPException(status_code=400, detail=e.detail) from e


@router.post("/{kb_id}/documents/process")
async def process_kb_documents_endpoint(
    kb_id: int,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rt: AiRuntimeSettings = Depends(require_active_ai_runtime),
):
    """
    Submit processing: create ProcessingTask and background ingest.
    Returns task ids for polling; chunk params match preview.

    Body may be object: `{ "upload_results": [...], "chunk_size", ... }`;
    Or legacy array `[{ "upload_id": ... }]` (default chunks 1000/200).
    """
    try:
        raw = await request.json()
        if isinstance(raw, list):
            body = ProcessDocumentsRequest(upload_results=raw)
        else:
            body = ProcessDocumentsRequest.model_validate(raw)
        return submit_document_processing(
            db,
            current_user.id,
            kb_id,
            body.upload_results,
            background_tasks,
            _rt,
            chunk_size=body.chunk_size,
            chunk_overlap=body.chunk_overlap,
            parent_chunk_size=body.parent_chunk_size,
            parent_chunk_overlap=body.parent_chunk_overlap,
            child_chunk_size=body.child_chunk_size,
            child_chunk_overlap=body.child_chunk_overlap,
        )
    except ResourceNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.detail) from e
    except BadRequestError as e:
        raise HTTPException(status_code=400, detail=e.detail) from e
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=e.errors()) from e


@router.post("/cleanup")
async def cleanup_temp_files_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Clean stale temp uploads and orphan tasks globally."""
    return cleanup_temp_files(db)


@router.get("/{kb_id}/documents/tasks")
async def get_processing_tasks_endpoint(
    kb_id: int,
    task_ids: str = Query(..., description="Comma-separated task ids to poll"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Batch query processing task status."""
    try:
        return get_processing_tasks_status(
            db, current_user.id, kb_id, task_ids
        )
    except ResourceNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.detail) from e


@router.post("/{kb_id}/documents/{doc_id}/replace")
async def replace_document_endpoint(
    kb_id: int,
    doc_id: int,
    file: UploadFile,
    chunk_size: int = Query(
        1000,
        ge=1,
        le=500_000,
        description="Max chunk characters",
    ),
    chunk_overlap: int = Query(
        200,
        ge=0,
        le=500_000,
        description="Chunk overlap characters",
    ),
    parent_chunk_size: int | None = Query(
        None,
        ge=1,
        le=500_000,
        description="Parent chunk max size (derive from chunk_size if omitted with siblings)",
    ),
    parent_chunk_overlap: int | None = Query(
        None,
        ge=0,
        le=500_000,
        description="Parent chunk overlap",
    ),
    child_chunk_size: int | None = Query(
        None,
        ge=1,
        le=500_000,
        description="Child chunk max size",
    ),
    child_chunk_overlap: int | None = Query(
        None,
        ge=0,
        le=500_000,
        description="Child chunk overlap",
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rt: AiRuntimeSettings = Depends(require_active_ai_runtime),
):
    """Re-upload same name: overwrite MinIO and incremental vectors."""
    del _rt  # Dependency ensures model config; process_document reloads runtime
    try:
        return await replace_kb_document(
            db,
            current_user.id,
            kb_id,
            doc_id,
            file,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            parent_chunk_size=parent_chunk_size,
            parent_chunk_overlap=parent_chunk_overlap,
            child_chunk_size=child_chunk_size,
            child_chunk_overlap=child_chunk_overlap,
        )
    except ResourceNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.detail) from e
    except BadRequestError as e:
        raise HTTPException(status_code=400, detail=e.detail) from e


@router.get("/{kb_id}/documents/{doc_id}", response_model=DocumentResponse)
async def get_document_endpoint(
    *,
    db: Session = Depends(get_db),
    kb_id: int,
    doc_id: int,
    current_user: User = Depends(get_current_user),
) -> Any:
    """Document detail with chunk counts."""
    try:
        return get_document_detail(db, current_user.id, kb_id, doc_id)
    except ResourceNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.detail) from e


@router.delete("/{kb_id}/documents/{doc_id}")
async def delete_document_endpoint(
    *,
    db: Session = Depends(get_db),
    kb_id: int,
    doc_id: int,
    current_user: User = Depends(get_current_user),
    _rt: AiRuntimeSettings = Depends(require_active_ai_runtime),
) -> Any:
    """Delete one document (vectors, object store, DB)."""
    try:
        return delete_one_document(db, current_user.id, kb_id, doc_id, _rt)
    except ResourceNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.detail) from e
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete document: {str(e)}") from e


@router.post("/{kb_id}/documents/batch-delete")
async def batch_delete_documents_endpoint(
    kb_id: int,
    body: BatchDeleteDocumentsRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rt: AiRuntimeSettings = Depends(require_active_ai_runtime),
) -> Any:
    """Batch delete documents independently."""
    try:
        return batch_delete_documents(
            db, current_user.id, kb_id, body.document_ids, _rt
        )
    except ResourceNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.detail) from e
    except BadRequestError as e:
        raise HTTPException(status_code=400, detail=e.detail) from e


@router.get("/{kb_id}/chunks/{chunk_id}", response_model=ChunkDetailResponse)
def get_chunk_detail_endpoint(
    kb_id: int,
    chunk_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """Chunk detail for citations; validates KB ownership."""
    repo = KnowledgeRepository(db)
    kb_ent = repo.get_owned_kb(kb_id, current_user.id)
    if kb_ent is None:
        raise HTTPException(status_code=404, detail=f"Knowledge base not found{kb_id}")
    chunk = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.id == chunk_id, DocumentChunk.kb_id == kb_id)
        .first()
    )
    if chunk is None:
        raise HTTPException(status_code=404, detail="Chunk not found")
    doc_row = None
    if chunk.document_id:
        doc_row = (
            db.query(Document)
            .filter(
                Document.id == chunk.document_id,
                Document.knowledge_base_id == kb_id,
            )
            .first()
        )
    pc_kb = bool(kb_ent.parent_child_chunking)
    meta = dict(chunk.chunk_metadata or {})
    raw_pid = meta.get("parent_chunk_id")
    pid = str(raw_pid).strip() if raw_pid is not None and str(raw_pid).strip() else None
    parent_text: Optional[str] = None
    if pid:
        parent = (
            db.query(DocumentChunk)
            .filter(DocumentChunk.id == pid, DocumentChunk.kb_id == kb_id)
            .first()
        )
        if parent and parent.chunk_metadata:
            parent_text = dict(parent.chunk_metadata).get("page_content") or None
    return ChunkDetailResponse(
        id=chunk.id,
        kb_id=chunk.kb_id,
        document_id=chunk.document_id,
        file_name=chunk.file_name,
        chunk_metadata=chunk.chunk_metadata,
        document_file_path=doc_row.file_path if doc_row else None,
        parent_child_chunking=pc_kb,
        parent_chunk_id=pid,
        parent_page_content=parent_text,
    )


@router.post("/test-retrieval")
async def test_retrieval_endpoint(
    request: TestRetrievalRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rt: AiRuntimeSettings = Depends(require_active_ai_runtime),
) -> Any:
    """Console retrieval test with scored chunks."""
    try:
        return kb_similarity_search(
            db,
            current_user.id,
            request.kb_id,
            request.query,
            request.top_k,
            not_found_detail=f"Knowledge base not found{request.kb_id}",
        )
    except ResourceNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.detail) from e
    except HTTPException:
        raise
    except Exception as e:
        logger.error("test-retrieval error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e
