"""
Knowledge base document lifecycle
================
Upload, preview, enqueue, poll, detail, delete, batch delete, temp cleanup.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import time
from io import BytesIO
from typing import Any, Dict, List, Literal, Optional

from fastapi import BackgroundTasks, HTTPException, UploadFile
from minio.error import MinioException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import BadRequestError, ResourceNotFoundError
from app.core.minio import get_minio_client
from app.models.knowledge import Document, DocumentUpload, ProcessingTask
from app.modules.knowledge.repository import KnowledgeRepository
from app.schemas.ai_runtime import AiRuntimeSettings
from app.schemas.knowledge import DocumentResponse, PreviewRequest
from app.shared.ai_runtime_loader import AiRuntimeNotConfigured
from app.shared.ai_runtime_scope import ai_runtime_scope
from app.db.session import SessionLocal
from app.modules.knowledge.document_processor import (
    PreviewResult,
    preview_document,
    process_document,
    process_document_background,
)
from app.shared.embedding.embedding_factory import EmbeddingsFactory
from app.shared.vector_store import VectorStoreFactory

logger = logging.getLogger(__name__)

BATCH_DELETE_DOCS_MAX = 100


def _validate_split_params(
    chunk_size: int,
    chunk_overlap: int,
    *,
    parent_chunk_size: Optional[int] = None,
    parent_chunk_overlap: Optional[int] = None,
    child_chunk_size: Optional[int] = None,
    child_chunk_overlap: Optional[int] = None,
    use_parent_child: bool = False,
) -> None:
    """Validate chunk params; parent-child quad all-or-none; overlap < size per group."""
    if chunk_overlap >= chunk_size:
        raise BadRequestError("chunk_overlap must be less than chunk_size")
    group = (
        parent_chunk_size,
        parent_chunk_overlap,
        child_chunk_size,
        child_chunk_overlap,
    )
    if any(x is not None for x in group) and not all(x is not None for x in group):
        raise BadRequestError(
            "Parent-child requires parent_chunk_size, parent_chunk_overlap, "
            "child_chunk_size, child_chunk_overlap together, or omit all to derive from chunk_size"
        )
    if use_parent_child and all(x is not None for x in group):
        ps, po, cs, co = group
        assert ps is not None and po is not None and cs is not None and co is not None
        if po >= ps:
            raise BadRequestError("parent_chunk_overlap must be less than parent_chunk_size")
        if co >= cs:
            raise BadRequestError("child_chunk_overlap must be less than child_chunk_size")


def _upload_basename(filename: str | None) -> str:
    if not filename:
        return ""
    return os.path.basename(filename.replace("\\", "/"))


async def replace_kb_document(
    db: Session,
    user_id: int,
    kb_id: int,
    doc_id: int,
    file: UploadFile,
    *,
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
    parent_chunk_size: Optional[int] = None,
    parent_chunk_overlap: Optional[int] = None,
    child_chunk_size: Optional[int] = None,
    child_chunk_overlap: Optional[int] = None,
) -> dict:
    """
    Replace ingested doc: upload name must match document.file_name; write MinIO then
    call process_document for incremental chunk update.
    """
    repo = KnowledgeRepository(db)
    kb_ent = repo.get_owned_kb(kb_id, user_id)
    if not kb_ent:
        raise ResourceNotFoundError("Knowledge base not found")
    document = repo.get_document_owned(kb_id, doc_id, user_id)
    if not document:
        raise ResourceNotFoundError("Document not found")

    incoming = _upload_basename(file.filename)
    if not incoming:
        raise BadRequestError("File name is required")
    use_pc = bool(kb_ent.parent_child_chunking) or settings.RAG_PARENT_CHILD_INGEST
    _validate_split_params(
        chunk_size,
        chunk_overlap,
        parent_chunk_size=parent_chunk_size,
        parent_chunk_overlap=parent_chunk_overlap,
        child_chunk_size=child_chunk_size,
        child_chunk_overlap=child_chunk_overlap,
        use_parent_child=use_pc,
    )
    if incoming != document.file_name:
        raise BadRequestError(
            f"File name must match original (was: {document.file_name}, upload: {incoming}）"
        )

    content = await file.read()
    file_size = len(content)
    file_hash = hashlib.sha256(content).hexdigest()

    minio_client = get_minio_client()
    ct = file.content_type or document.content_type or "application/octet-stream"
    try:
        minio_client.put_object(
            bucket_name=settings.MINIO_BUCKET_NAME,
            object_name=document.file_path,
            data=BytesIO(content),
            length=file_size,
            content_type=ct,
        )
    except MinioException as e:
        logger.error("MinIO write failed during document replace: %s", e)
        raise BadRequestError(f"Failed to write to object storage: {e}") from e

    try:
        await process_document(
            document.file_path,
            document.file_name,
            kb_id,
            document.id,
            user_id,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            parent_chunk_size=parent_chunk_size,
            parent_chunk_overlap=parent_chunk_overlap,
            child_chunk_size=child_chunk_size,
            child_chunk_overlap=child_chunk_overlap,
        )
    except Exception as e:
        logger.error("replace_kb_document failed: %s", e, exc_info=True)
        raise BadRequestError(f"Incremental processing failed: {e}") from e

    document.file_hash = file_hash # type: ignore
    document.file_size = file_size # type: ignore
    document.content_type = ct # type: ignore
    # Keep processing row: replace bypasses upload queue
    db.add(
        ProcessingTask(
            knowledge_base_id=kb_id,
            document_id=document.id,
            document_upload_id=None,
            status="completed",
            error_message=None,
        )
    )
    db.commit()
    db.refresh(document)

    return {
        "document_id": document.id,
        "file_name": document.file_name,
        "file_hash": document.file_hash,
        "file_size": document.file_size,
        "message": "Replaced and incrementally updated vectors",
    }


async def process_document_replace_background(
    task_id: int,
    kb_id: int,
    user_id: int,
    data: dict,
) -> None:
    """
    Same-name overwrite in first upload: content in permanent MinIO path,
    process_document incremental vectors and update Document metadata.
    """
    db = SessionLocal()
    try:
        task = (
            db.query(ProcessingTask).filter(ProcessingTask.id == task_id).first()
        )
        if not task:
            logger.error("replace task missing: task_id=%s", task_id)
            return
        task.status = "processing" # type: ignore
        db.commit()

        doc_id = data["document_id"]
        document = db.query(Document).filter(Document.id == doc_id).first()
        if not document:
            raise RuntimeError("Document does not exist")

        await process_document(
            document.file_path,
            document.file_name,
            kb_id,
            doc_id,
            user_id,
            chunk_size=data.get("chunk_size", 1000),
            chunk_overlap=data.get("chunk_overlap", 200),
            parent_chunk_size=data.get("parent_chunk_size"),
            parent_chunk_overlap=data.get("parent_chunk_overlap"),
            child_chunk_size=data.get("child_chunk_size"),
            child_chunk_overlap=data.get("child_chunk_overlap"),
        )

        document = db.query(Document).filter(Document.id == doc_id).first()
        if document:
            document.file_hash = data["file_hash"]
            document.file_size = data["file_size"]
            document.content_type = data["content_type"]
        task = (
            db.query(ProcessingTask).filter(ProcessingTask.id == task_id).first()
        )
        if task:
            task.status = "completed" # type: ignore
            task.error_message = None # type: ignore
        db.commit()
    except Exception as e:
        logger.error(
            "replace background processing failed task_id=%s: %s", task_id, e, exc_info=True
        )
        try:
            task = (
                db.query(ProcessingTask)
                .filter(ProcessingTask.id == task_id)
                .first()
            )
            if task:
                task.status = "failed" # type: ignore
                task.error_message = str(e) # type: ignore
                db.commit()
        except Exception:
            db.rollback()
        raise
    finally:
        db.close()


def delete_document_core(
    db: Session,
    kb_id: int,
    doc_id: int,
    user_id: int,
) -> Literal["ok", "not_found"]:
    """
    Delete one document (vectors, MinIO, tasks, row).
    Commit on success; rollback and raise on error; not_found when missing.
    """
    repo = KnowledgeRepository(db)
    document = repo.get_document_for_delete(kb_id, doc_id, user_id)
    if not document:
        return "not_found"

    try:
        chunk_ids = repo.list_chunk_id_strings(doc_id)
        if chunk_ids:
            try:
                with ai_runtime_scope(db, user_id):
                    embeddings = EmbeddingsFactory.create()
                    vector_store = VectorStoreFactory.create(
                        collection_name=f"kb_{kb_id}",
                        embedding_function=embeddings,
                    )
                    try:
                        vector_store.delete(chunk_ids)
                        logger.info(
                            "Deleted %s vector chunks for document %s",
                            doc_id,
                            len(chunk_ids),
                        )
                    except Exception as e:
                        logger.warning("Vector chunk delete failed (continuing): %s", e)
            except AiRuntimeNotConfigured as e:
                logger.warning("No model config; skipping vector delete: %s", e.detail)

        minio_client = get_minio_client()
        try:
            minio_client.remove_object(settings.MINIO_BUCKET_NAME, document.file_path)
            logger.info("Deleted MinIO file: %s", document.file_path)
        except MinioException as e:
            logger.warning("MinIO delete failed (continuing DB delete): %s", e)

        repo.delete_processing_tasks_for_document(doc_id)
        db.delete(document)
        db.commit()
        return "ok"
    except Exception as e:
        db.rollback()
        logger.error("Delete document %s failed: %s", doc_id, e)
        raise


async def upload_kb_documents(
    db: Session,
    user_id: int,
    kb_id: int,
    files: List[UploadFile],
    _rt: AiRuntimeSettings,
) -> List[dict]:
    """
    Upload files to MinIO and create DB rows.
    """
    repo = KnowledgeRepository(db)
    if not repo.get_owned_kb(kb_id, user_id):
        raise ResourceNotFoundError("Knowledge base not found")

    results: List[dict] = []
    minio_client = get_minio_client()

    for file in files:
        # 1.Dedup files (SHA-256)
        file_content = await file.read()
        file_hash = hashlib.sha256(file_content).hexdigest()

        existing = repo.find_document_by_name_and_hash(
            kb_id, file.filename or "", file_hash
        )
        if existing:
            results.append(
                {
                    "document_id": existing.id,
                    "file_name": existing.file_name,
                    "status": "exists",
                    "message": "File already exists and is processed",
                    "skip_processing": True,
                }
            )
            continue

        # Same name new content: overwrite path then incremental vectors
        existing_same_name = repo.find_document_by_filename_in_kb(
            kb_id, file.filename or ""
        )
        if existing_same_name:
            file_size = len(file_content)
            ct = (
                file.content_type
                or existing_same_name.content_type
                or "application/octet-stream"
            )
            try:
                minio_client.put_object(
                    bucket_name=settings.MINIO_BUCKET_NAME,
                    object_name=existing_same_name.file_path,
                    data=BytesIO(file_content),
                    length=file_size,
                    content_type=ct,
                )
            except MinioException as e:
                logger.error("Failed to overwrite existing document：%s", e)
                raise HTTPException(status_code=500, detail="File upload failed") from e
            results.append(
                {
                    "document_id": existing_same_name.id,
                    "file_name": file.filename or "",
                    "file_hash": file_hash,
                    "file_size": file_size,
                    "content_type": ct,
                    "status": "pending_replace",
                    "skip_processing": False,
                    "replace": True,
                }
            )
            continue

        # 2.Upload to MinIO temp
        temp_path = f"kb_{kb_id}/temp/{file.filename}"
        try:
            file_size = len(file_content)
            minio_client.put_object(
                bucket_name=settings.MINIO_BUCKET_NAME,
                object_name=temp_path,
                data=BytesIO(file_content),
                length=file_size,
                content_type=file.content_type or "application/octet-stream",
            )
        except MinioException as e:
            logger.error("MinIO upload failed：%s", e)
            raise HTTPException(status_code=500, detail="File upload failed") from e

        # 3.Create pending DB upload row
        upload = DocumentUpload(
            knowledge_base_id=kb_id,
            file_name=file.filename,
            file_hash=file_hash,
            file_size=len(file_content),
            content_type=file.content_type,
            temp_path=temp_path,
        )
        db.add(upload)
        db.commit()
        db.refresh(upload)

        results.append(
            {
                "upload_id": upload.id,
                "file_name": file.filename,
                "temp_path": temp_path,
                "status": "pending",
                "skip_processing": False,
            }
        )

    return results


async def preview_kb_documents(
    db: Session,
    user_id: int,
    kb_id: int,
    preview_request: PreviewRequest,
) -> Dict[int, PreviewResult]:
    """Validate doc ownership; empty ids returns {}."""
    repo = KnowledgeRepository(db)
    kb_ent = repo.get_owned_kb(kb_id, user_id)
    if not kb_ent:
        raise ResourceNotFoundError("Knowledge base not found")
    use_pc = bool(kb_ent.parent_child_chunking) or settings.RAG_PARENT_CHILD_INGEST
    _validate_split_params(
        preview_request.chunk_size,
        preview_request.chunk_overlap,
        parent_chunk_size=preview_request.parent_chunk_size,
        parent_chunk_overlap=preview_request.parent_chunk_overlap,
        child_chunk_size=preview_request.child_chunk_size,
        child_chunk_overlap=preview_request.child_chunk_overlap,
        use_parent_child=use_pc,
    )
    results: Dict[int, PreviewResult] = {}
    for doc_id in preview_request.document_ids:
        document = repo.get_document_owned(kb_id, doc_id, user_id)
        if document:
            file_path = document.file_path
        else:
            upload = repo.get_upload_owned(kb_id, doc_id, user_id)
            if not upload:
                raise ResourceNotFoundError(f"Document not found{doc_id}")
            file_path = upload.temp_path

        preview = await preview_document(
            file_path,
            chunk_size=preview_request.chunk_size,
            chunk_overlap=preview_request.chunk_overlap,
            kb_id=kb_id,
            use_parent_child=use_pc,
            parent_chunk_size=preview_request.parent_chunk_size,
            parent_chunk_overlap=preview_request.parent_chunk_overlap,
            child_chunk_size=preview_request.child_chunk_size,
            child_chunk_overlap=preview_request.child_chunk_overlap,
        )
        results[doc_id] = preview

    return results


def submit_document_processing(
    db: Session,
    user_id: int,
    kb_id: int,
    upload_results: List[dict],
    background_tasks: BackgroundTasks,
    _rt: AiRuntimeSettings,
    *,
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
    parent_chunk_size: Optional[int] = None,
    parent_chunk_overlap: Optional[int] = None,
    child_chunk_size: Optional[int] = None,
    child_chunk_overlap: Optional[int] = None,
) -> dict:
    """
    Submit pending uploads to processing queue.

    Flow:
    1. Verify user owns KB
    2. Filter skips from upload results
    3. Create ProcessingTask per pending doc
    4. Batch insert tasks and commit
    5. Enqueue BackgroundTasks workers
    6. Return task map for polling

    Args:
        db: DB session
        user_id: Current user id
        kb_id: Knowledge base id
        upload_results: upload_kb_documents results with upload_id / skip_processing
        background_tasks: FastAPI BackgroundTasks
        _rt: AI runtime (unused; API compat)

    Returns:
        {"tasks": [{"upload_id": int, "task_id": int}, ...]}
    """
    start_time = time.time()

    # 1. Verify KB ownership
    repo = KnowledgeRepository(db)
    kb_ent = repo.get_owned_kb(kb_id, user_id)
    if not kb_ent:
        raise ResourceNotFoundError("Knowledge base not found")
    use_pc = bool(kb_ent.parent_child_chunking) or settings.RAG_PARENT_CHILD_INGEST
    _validate_split_params(
        chunk_size,
        chunk_overlap,
        parent_chunk_size=parent_chunk_size,
        parent_chunk_overlap=parent_chunk_overlap,
        child_chunk_size=child_chunk_size,
        child_chunk_overlap=child_chunk_overlap,
        use_parent_child=use_pc,
    )

    task_info: List[dict] = []
    ordered: List[tuple] = []

    # 2. Filter skips; preserve order for uploads and replaces
    for result in upload_results:
        if result.get("skip_processing"):
            continue
        if result.get("replace"):
            ordered.append(("replace", result))
        else:
            uid = result.get("upload_id")
            if uid is not None:
                ordered.append(("upload", uid))

    if not ordered:
        return {"tasks": []}

    upload_ids = [p for kind, p in ordered if kind == "upload"]
    uploads_dict = (
        {u.id: u for u in repo.get_uploads_by_ids(upload_ids)} if upload_ids else {}
    )

    all_tasks: List[ProcessingTask] = []
    for kind, payload in ordered:
        if kind == "upload":
            upload = uploads_dict.get(payload)
            if not upload:
                raise ResourceNotFoundError(f"Upload record not found {payload}")
            all_tasks.append(
                ProcessingTask(
                    document_upload_id=payload,
                    knowledge_base_id=kb_id,
                    status="pending",
                )
            )
        else:
            all_tasks.append(
                ProcessingTask(
                    document_id=payload["document_id"],
                    knowledge_base_id=kb_id,
                    document_upload_id=None,
                    status="pending",
                )
            )

    repo.add_processing_tasks(all_tasks)
    db.commit()
    for task in all_tasks:
        db.refresh(task)

    task_data: List[dict] = []
    for i, (kind, payload) in enumerate(ordered):
        task = all_tasks[i]
        if kind == "upload":
            upload = uploads_dict[payload]
            task_info.append({"upload_id": payload, "task_id": task.id})
            task_data.append(
                {
                    "task_id": task.id,
                    "replace": False,
                    "temp_path": upload.temp_path,
                    "file_name": upload.file_name,
                }
            )
        else:
            task_info.append(
                {"document_id": payload["document_id"], "task_id": task.id}
            )
            task_data.append(
                {
                    "task_id": task.id,
                    "replace": True,
                    "document_id": payload["document_id"],
                    "file_name": payload["file_name"],
                    "file_hash": payload["file_hash"],
                    "file_size": payload["file_size"],
                    "content_type": payload["content_type"],
                }
            )

    chunk_bundle = {
        "chunk_size": chunk_size,
        "chunk_overlap": chunk_overlap,
        "parent_chunk_size": parent_chunk_size,
        "parent_chunk_overlap": parent_chunk_overlap,
        "child_chunk_size": child_chunk_size,
        "child_chunk_overlap": child_chunk_overlap,
    }
    for td in task_data:
        td.update(chunk_bundle)

    # 7. Register background vectorization after HTTP response
    background_tasks.add_task(add_processing_tasks_to_queue, task_data, kb_id, user_id)

    elapsed = round(time.time() - start_time, 2)
    logger.info("Submitted %s processing tasks in %ss", len(task_info), elapsed)
    return {"tasks": task_info}


async def add_processing_tasks_to_queue(
    task_data: List[dict], kb_id: int, user_id: int
):
    """
    Concurrent doc processing after response.

    Runs in BackgroundTasks after response,
    parsing, chunking, embedding, vector write.
    """
    # Return early when no tasks
    if not task_data:
        return

    # asyncio.gather all document jobs;
    # return_exceptions=True isolates failures;
    # exceptions land in results list
    async def _run_one(data: dict):
        if data.get("replace"):
            return await process_document_replace_background(
                data["task_id"], kb_id, user_id, data
            )
        return await process_document_background(
            data["temp_path"],
            data["file_name"],
            kb_id,
            data["task_id"],
            None,
            user_id=user_id,
            chunk_size=data.get("chunk_size", 1000),
            chunk_overlap=data.get("chunk_overlap", 200),
            parent_chunk_size=data.get("parent_chunk_size"),
            parent_chunk_overlap=data.get("parent_chunk_overlap"),
            child_chunk_size=data.get("child_chunk_size"),
            child_chunk_overlap=data.get("child_chunk_overlap"),
        )

    results = await asyncio.gather(
        *[_run_one(data) for data in task_data],
        return_exceptions=True,
    )

    # Log per-task failures
    for data, res in zip(task_data, results):
        if isinstance(res, Exception):
            logger.error(
                "Document processing failed task_id=%s file=%s: %s",
                data.get("task_id"),
                data.get("file_name"),
                res,
                # Log traceback when present
                exc_info=res if res.__traceback__ else None,
            )

    # Batch end log
    logger.info(
        "Document batch finished: %s tasks (failures logged above)",
        len(task_data),
    )


def cleanup_temp_files(db: Session) -> dict:
    """
    Clean temp uploads and orphan tasks.
    1. Protected: pending upload with pending/processing task
    2. Others: delete tasks, MinIO, upload row
    3. Delete orphan ProcessingTasks
    """
    repo = KnowledgeRepository(db)

    protected_subq = repo.list_running_upload_ids_subquery()

    uploads_to_delete = repo.list_uploads_eligible_for_cleanup(protected_subq)
    upload_ids_to_delete = [u.id for u in uploads_to_delete]

    deleted_tasks = 0
    if upload_ids_to_delete:
        deleted_tasks = repo.delete_tasks_for_upload_ids(upload_ids_to_delete)

    orphan_tasks_deleted = repo.delete_orphan_processing_tasks()
    deleted_tasks += orphan_tasks_deleted

    minio_client = get_minio_client()
    for upload in uploads_to_delete:
        try:
            minio_client.remove_object(
                bucket_name=settings.MINIO_BUCKET_NAME, object_name=upload.temp_path
            )
        except MinioException as e:
            logger.error("Failed to delete temp file %s: %s", upload.temp_path, e)
        repo.delete_upload_row(upload)

    db.commit()

    msg = f"Cleaned{len(uploads_to_delete)} upload rows,{deleted_tasks} processing task rows"
    if orphan_tasks_deleted:
        msg += f" (including {orphan_tasks_deleted} orphan tasks)"
    return {"message": msg}


def get_processing_tasks_status(
    db: Session, user_id: int, kb_id: int, task_ids_csv: str
) -> dict:
    """
    Get processing task status
    """
    repo = KnowledgeRepository(db)
    if not repo.get_owned_kb(kb_id, user_id):
        raise ResourceNotFoundError("Knowledge base not found")

    task_id_list = [int(x.strip()) for x in task_ids_csv.split(",")]
    tasks = repo.get_processing_tasks_for_kb(kb_id, task_id_list)
    return {
        task.id: {
            "document_id": task.document_id,
            "status": task.status,
            "error_message": task.error_message,
            "upload_id": task.document_upload_id,
            "file_name": (
                task.document_upload.file_name
                if task.document_upload
                else (task.document.file_name if task.document else None)
            ),
        }
        for task in tasks
    }


def get_document_detail(
    db: Session, user_id: int, kb_id: int, doc_id: int
) -> DocumentResponse:
    """
    Get file detail
    """
    repo = KnowledgeRepository(db)
    document = repo.get_document_owned(kb_id, doc_id, user_id)
    if not document:
        raise ResourceNotFoundError("File not found")

    kb = repo.get_owned_kb(kb_id, user_id)
    parent_child = bool(kb and kb.parent_child_chunking)
    chunk_count = repo.count_chunks(doc_id)
    parent_n = repo.count_parent_chunks(doc_id) if parent_child else 0
    child_n = max(0, chunk_count - parent_n) if parent_child else chunk_count
    return DocumentResponse(
        id=document.id,
        file_name=document.file_name,
        file_path=document.file_path,
        file_hash=document.file_hash,
        file_size=document.file_size,
        content_type=document.content_type,
        knowledge_base_id=document.knowledge_base_id,
        created_at=document.created_at,
        updated_at=document.updated_at,
        processing_tasks=document.processing_tasks,
        chunk_count=chunk_count,
        parent_chunk_count=parent_n if parent_child else None,
        child_chunk_count=child_n if parent_child else None,
        parent_child_chunking=parent_child,
    )


def delete_one_document(
    db: Session,
    user_id: int,
    kb_id: int,
    doc_id: int,
    _rt: AiRuntimeSettings,
) -> dict:
    """
    Delete one file
    """
    result = delete_document_core(db, kb_id, doc_id, user_id)
    if result == "not_found":
        raise ResourceNotFoundError("File not found")
    return {"message": "Document deleted", "doc_id": doc_id}


def batch_delete_documents(
    db: Session,
    user_id: int,
    kb_id: int,
    document_ids: List[int],
    _rt: AiRuntimeSettings,
) -> dict:
    """
    Batch delete documents
    """
    repo = KnowledgeRepository(db)
    if not repo.get_owned_kb(kb_id, user_id):
        raise ResourceNotFoundError("Knowledge base not found")

    raw_ids = list(dict.fromkeys(document_ids))
    ids = [i for i in raw_ids if i > 0]
    if not ids:
        raise BadRequestError("Provide at least one valid document_id")
    if len(ids) > BATCH_DELETE_DOCS_MAX:
        raise BadRequestError(f"At most {BATCH_DELETE_DOCS_MAX} documents can be deleted per request")

    deleted: List[int] = []
    failed: List[Dict[str, Any]] = []

    for doc_id in ids:
        try:
            result = delete_document_core(db, kb_id, doc_id, user_id)
            if result == "ok":
                deleted.append(doc_id)
            else:
                failed.append({"doc_id": doc_id, "detail": "File not found"})
        except Exception as e:
            failed.append({"doc_id": doc_id, "detail": str(e)})

    return {"deleted": deleted, "failed": failed}
