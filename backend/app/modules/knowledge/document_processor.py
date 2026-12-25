"""
Document processing service (core)
==================
Parse, chunk, embed, and persist documents.

Flow:
1. upload_document: upload to MinIO (internal)
2. preview_document: fetch from MinIO, parse, chunk, preview
3. process_document_background: parse → chunk → embed → vector DB and MySQL

Note: parsing/embedding are blocking; run via asyncio.to_thread,
or the event loop stalls and APIs hang.
"""

import asyncio
import logging
import os
import hashlib
import tempfile
import traceback
from datetime import datetime
from app.db.session import SessionLocal
from io import BytesIO
from typing import Any, Dict, List, Optional, Set, Tuple
from fastapi import UploadFile
from langchain_community.document_loaders import (
    PyPDFLoader,
    Docx2txtLoader,
    UnstructuredMarkdownLoader,
    TextLoader,
)
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document as LangchainDocument
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.minio import get_minio_client
from app.models.knowledge import ProcessingTask, Document, DocumentChunk, KnowledgeBase
from app.shared.chunk_record import ChunkRecord
from minio.error import MinioException
from minio import Minio
from minio.commonconfig import CopySource
from app.shared.vector_store import VectorStoreFactory
from app.shared.embedding.embedding_factory import EmbeddingsFactory
from app.shared.ai_runtime_loader import (
    AiRuntimeNotConfigured,
    load_ai_runtime_for_user,
)
from app.shared.ai_runtime_context import reset_ai_runtime_token, set_ai_runtime_token
from app.shared.ai_runtime_scope import ai_runtime_scope


class UploadResult(BaseModel):
    """Upload result"""

    file_path: str
    file_name: str
    file_size: int
    content_type: str
    file_hash: str


class TextChunk(BaseModel):
    """Text chunk"""

    content: str
    metadata: Optional[Dict] = None


class PreviewResult(BaseModel):
    """Chunk preview result"""

    chunks: List[TextChunk]
    #: total chunks = parents + children (parents in document_chunks; only children embedded)
    total_chunks: int
    parent_chunk_count: int = 0
    child_chunk_count: int = 0
    #: parent chunk spec for incremental ingest; not in API serialization
    parent_rows_spec: List[Dict[str, Any]] = Field(default_factory=list, exclude=True)


def split_documents_for_kb_ingest(
    documents: List[LangchainDocument],
    *,
    kb_id: int,
    file_name: str,
    chunk_size: int,
    chunk_overlap: int,
    use_parent_child: bool,
    parent_chunk_size: Optional[int] = None,
    parent_chunk_overlap: Optional[int] = None,
    child_chunk_size: Optional[int] = None,
    child_chunk_overlap: Optional[int] = None,
) -> Tuple[List[LangchainDocument], List[Dict[str, Any]]]:
    """
    Chunk per KB policy: recursive or parent-child (child list + parent metadata).

    Parent-child: use four params when all set; else derive splitters from chunk_size/overlap.
    """
    # 1. Plain mode: split by size
    if not use_parent_child:
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size, chunk_overlap=chunk_overlap
        )
        out = text_splitter.split_documents(documents)
        return out, []
    # 2. Parent-child: two-level splitters
    pc_all = (
        parent_chunk_size is not None
        and parent_chunk_overlap is not None
        and child_chunk_size is not None
        and child_chunk_overlap is not None
    )
    if pc_all:
        ps_sz = parent_chunk_size
        ps_ov = parent_chunk_overlap
        cs_sz = child_chunk_size
        cs_ov = child_chunk_overlap
    else:
        ps_sz = max(chunk_size * 2, 1600)
        ps_ov = min(chunk_overlap * 2, 200)
        cs_sz = max(chunk_size // 2, 400)
        cs_ov = min(chunk_overlap // 2, 80)
    parent_splitter = RecursiveCharacterTextSplitter(
        chunk_size=ps_sz, chunk_overlap=ps_ov
    )
    child_splitter = RecursiveCharacterTextSplitter(
        chunk_size=cs_sz, chunk_overlap=cs_ov
    )
    child_docs: List[LangchainDocument] = []
    parent_rows_spec: List[Dict[str, Any]] = []
    # 3. Parent id/metadata per parent (index in hash avoids PK clashes)
    for p_idx, parent_doc in enumerate(parent_splitter.split_documents(documents)):
        parent_id = hashlib.sha256(
            f"{kb_id}:{file_name}:parent:{p_idx}:{parent_doc.page_content}".encode()
        ).hexdigest()
        pm = dict(parent_doc.metadata)
        pm["source"] = file_name
        pm["kb_id"] = kb_id
        pm["chunk_id"] = parent_id
        pm["is_parent"] = True
        parent_rows_spec.append(
            {"id": parent_id, "page_content": parent_doc.page_content, "meta": pm}
        )
        for child in child_splitter.split_documents([parent_doc]):
            child.metadata["parent_chunk_id"] = parent_id
            child_docs.append(child)
    return child_docs, parent_rows_spec


async def process_document(
    file_path: str,
    file_name: str,
    kb_id: int,
    document_id: int,
    user_id: int,
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
    *,
    parent_chunk_size: Optional[int] = None,
    parent_chunk_overlap: Optional[int] = None,
    child_chunk_size: Optional[int] = None,
    child_chunk_overlap: Optional[int] = None,
) -> None:
    """
    Process document into vector store with incremental updates.

    Flow:
    1. Preview and chunk
    2. Hash chunks and diff
    3. Insert changed, delete removed
    4. Update vector store and ChunkRecord
    """
    logger = logging.getLogger(__name__)

    db = SessionLocal()
    try:
        rt = load_ai_runtime_for_user(db, user_id)
    except AiRuntimeNotConfigured as e:
        db.close()
        raise RuntimeError(e.detail) from e
    tok = set_ai_runtime_token(rt)
    try:
        kb_entity = db.query(KnowledgeBase).filter(KnowledgeBase.id == kb_id).first()
        use_pc = (
            bool(kb_entity and kb_entity.parent_child_chunking)
            or settings.RAG_PARENT_CHILD_INGEST
        )
        preview_result = await preview_document(
            file_path,
            chunk_size,
            chunk_overlap,
            kb_id=kb_id,
            use_parent_child=use_pc,
            parent_chunk_size=parent_chunk_size,
            parent_chunk_overlap=parent_chunk_overlap,
            child_chunk_size=child_chunk_size,
            child_chunk_overlap=child_chunk_overlap,
        )

        # Initialize embeddings
        logger.info("Initializing embedding model...")
        embeddings = EmbeddingsFactory.create()

        logger.info(f"Initializing vector store collection kb_{kb_id}")
        vector_store = VectorStoreFactory.create(
            collection_name=f"kb_{kb_id}",
            embedding_function=embeddings,
        )

        # Initialize chunk record manager
        chunk_manager = ChunkRecord(kb_id)

        # Existing chunk hashes for file
        existing_hashes = chunk_manager.list_chunks(file_name)

        # All hashes to keep this version (children + parents in parent-child mode).
        # Child-only hashes would delete parent rows via get_deleted_chunks.
        current_hashes: Set[str] = set()

        # Parent-child: persist parent rows first (no vectors)
        if preview_result.parent_rows_spec:
            parent_db_rows: List[Dict[str, Any]] = []
            for ps in preview_result.parent_rows_spec:
                pid = ps["id"]
                pmeta = dict(ps["meta"])
                pmeta["document_id"] = document_id
                ph = hashlib.sha256(
                    (ps["page_content"] + str(pmeta)).encode()
                ).hexdigest()
                current_hashes.add(ph)
                parent_db_rows.append(
                    {
                        "id": pid,
                        "kb_id": kb_id,
                        "document_id": document_id,
                        "file_name": file_name,
                        "metadata": {"page_content": ps["page_content"], **pmeta},
                        "hash": ph,
                    }
                )
            chunk_manager.add_chunks(parent_db_rows)

        # Prepare new chunks
        new_chunks = []
        documents_to_update = []

        for i, chunk in enumerate(preview_result.chunks):
            # Same order as sync path: chunk_id, metadata, hash
            # Index in id avoids duplicate content PK clashes
            chunk_id = hashlib.sha256(
                f"{kb_id}:{file_name}:{i}:{chunk.content}".encode()
            ).hexdigest()
            meta = dict(chunk.metadata) if chunk.metadata else {}
            meta["source"] = file_name
            meta["kb_id"] = kb_id
            meta["document_id"] = document_id
            meta["chunk_id"] = chunk_id
            chunk_hash = hashlib.sha256(
                (chunk.content + str(meta)).encode()
            ).hexdigest()
            current_hashes.add(chunk_hash)

            if chunk_hash in existing_hashes:
                continue

            # chunk_metadata: page_content + enriched metadata
            chunk_metadata = {"page_content": chunk.content, **meta}

            new_chunks.append(
                {
                    "id": chunk_id,
                    "kb_id": kb_id,
                    "document_id": document_id,
                    "file_name": file_name,
                    "metadata": chunk_metadata,
                    "hash": chunk_hash,
                }
            )

            doc = LangchainDocument(page_content=chunk.content, metadata=meta)
            documents_to_update.append(doc)

        # Add rows to DB and vector store (point id = document_chunks.id for delete)
        if new_chunks:
            logger.info(f"Adding {len(new_chunks)} new/updated chunks")
            chunk_manager.add_chunks(new_chunks)
            vector_store.add_documents(
                documents_to_update,
                ids=[c["id"] for c in new_chunks],
            )

        # Delete removed chunks
        chunks_to_delete = chunk_manager.get_deleted_chunks(current_hashes, file_name)
        if chunks_to_delete:
            logger.info(f"Deleting {len(chunks_to_delete)} moved chunks")
            chunk_manager.delete_chunks(chunks_to_delete)
            vector_store.delete(chunks_to_delete)

        logger.info("Document processing completed successfully")

    except Exception as e:
        logger.error(f"Error processing file: {str(e)}")
        raise
    finally:
        reset_ai_runtime_token(tok)
        db.close()


async def upload_document(file: UploadFile, kb_id: int) -> UploadResult:
    """
    Upload document to MinIO.

    Path format: kb_{kb_id}/{sanitized file name}
    Returns path, size, hash for downstream processing.
    """
    content = await file.read()
    file_size = len(content)

    file_hash = hashlib.sha256(content).hexdigest()

    # Sanitize file name
    file_name = "".join(c for c in file.filename if c.isalnum() or c in ("-", "_", ".")).strip()  # type: ignore
    object_path = f"kb_{kb_id}/{file_name}"

    content_types = {
        ".pdf": "application/pdf",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".md": "text/markdown",
        ".txt": "text/plain",
    }

    _, ext = os.path.splitext(file_name)  # file extension
    content_type = content_types.get(ext.lower(), "application/octet-stream")

    # Upload to MinIO
    minio_client = get_minio_client()
    try:
        minio_client.put_object(
            bucket_name=settings.MINIO_BUCKET_NAME,
            object_name=object_path,
            data=BytesIO(content),  # in-memory stream
            length=file_size,
            content_type=content_type,
        )
    except Exception as e:
        logging.error(f"Failed to upload file to MinIO: {str(e)}")
        raise

    return UploadResult(
        file_path=object_path,
        file_name=file_name,
        file_size=file_size,
        content_type=content_type,
        file_hash=file_hash,
    )


async def preview_document(
    file_path: str,
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
    *,
    kb_id: int = 0,
    use_parent_child: bool = False,
    parent_chunk_size: Optional[int] = None,
    parent_chunk_overlap: Optional[int] = None,
    child_chunk_size: Optional[int] = None,
    child_chunk_overlap: Optional[int] = None,
) -> PreviewResult:
    """
    Download from MinIO, parse, chunk, return preview.

    Formats: PDF, DOCX, Markdown, TXT.
    `use_parent_child` Requires kb_id; aligns with KB parent-child ingest or RAG_PARENT_CHILD_INGEST.
    """
    # Fetch file from MinIO
    minio_client = get_minio_client()
    _, ext = os.path.splitext(file_path)
    ext = ext.lower()

    # Download to temp file
    # Unique temp path before close (Windows file locks)
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=ext)
    temp_path = temp_file.name
    temp_file.close()

    minio_client.fget_object(
        bucket_name=settings.MINIO_BUCKET_NAME,
        object_name=file_path,
        file_path=temp_path,
    )

    try:
        # Choose document loader
        if ext == ".pdf":
            loader = PyPDFLoader(temp_path)
        elif ext == ".docx":
            loader = Docx2txtLoader(temp_path)
        elif ext == ".md":
            loader = UnstructuredMarkdownLoader(temp_path)
        else:  # default text loader
            loader = TextLoader(temp_path, encoding="utf-8")

        documents = loader.load()
        file_name = os.path.basename(file_path)
        eff_pc = bool(use_parent_child and kb_id > 0)
        chunks_lc, parent_spec = split_documents_for_kb_ingest(
            documents,
            kb_id=kb_id,
            file_name=file_name,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            use_parent_child=eff_pc,
            parent_chunk_size=parent_chunk_size,
            parent_chunk_overlap=parent_chunk_overlap,
            child_chunk_size=child_chunk_size,
            child_chunk_overlap=child_chunk_overlap,
        )
        preview_chunks = [
            TextChunk(content=c.page_content, metadata=dict(c.metadata or {}))
            for c in chunks_lc
        ]
        parent_n = len(parent_spec) if eff_pc else 0
        child_n = len(preview_chunks)
        return PreviewResult(
            chunks=preview_chunks,
            total_chunks=parent_n + child_n,
            parent_chunk_count=parent_n,
            child_chunk_count=child_n,
            parent_rows_spec=parent_spec,
        )
    finally:
        # Remove temp file manually
        os.unlink(temp_path)


def _process_document_background_sync(
    temp_path: str,
    file_name: str,
    kb_id: int,
    task_id: int,
    db: Session = None,
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
    user_id: Optional[int] = None,
    parent_chunk_size: Optional[int] = None,
    parent_chunk_overlap: Optional[int] = None,
    child_chunk_size: Optional[int] = None,
    child_chunk_overlap: Optional[int] = None,
) -> None:
    """
    Background document processing (sync, thread pool).

    Flow:
    1. Download from MinIO temp
    2. Parse and chunk
    3. Embed and write vectors
    4. Move to permanent path; create Document and chunks
    5. Update ProcessingTask and DocumentUpload status
    """
    logger = logging.getLogger(__name__)
    logger.info(f"Starting background processing for task {task_id}, file name: {file_name}")

    # Create new DB session when db not passed
    if db is None:
        db = SessionLocal()
        should_close_db = True
    else:
        should_close_db = False

    task = db.query(ProcessingTask).get(task_id)
    if not task:
        logger.error(f"Task not found {task_id}")
        return

    kb_row = db.query(KnowledgeBase).filter(KnowledgeBase.id == kb_id).first()
    uid = user_id
    if uid is None:
        uid = kb_row.user_id if kb_row else None

    try:
        logger.info(f"Task {task_id}: set status to processing")
        task.status = "processing"  # type: ignore
        db.commit()

        # 1. Download from temp path
        minio_client = get_minio_client()
        try:
            # Cross-platform temp dir
            local_temp_path = os.path.join(
                tempfile.gettempdir(), f"temp_{task_id}_{file_name}"
            )
            logger.info(
                f"Task {task_id}: downloading from MinIO to {local_temp_path}：{temp_path}"
            )
            minio_client.fget_object(
                bucket_name=settings.MINIO_BUCKET_NAME,
                object_name=temp_path,
                file_path=local_temp_path,
            )
            logger.info(f"Task {task_id}: download succeeded")
        except MinioException as e:
            error_msg = f"Failed to download temp file: {str(e)}"
            logger.error(f"Task {task_id}：{error_msg}")
            raise Exception(error_msg)

        try:
            # 2. Load and chunk document
            _, ext = os.path.splitext(file_name)
            ext = ext.lower()

            logger.info(f"Task {task_id}: loading extension {ext} document")
            # Select loader
            if ext == ".pdf":
                loader = PyPDFLoader(local_temp_path)
            elif ext == ".docx":
                loader = Docx2txtLoader(local_temp_path)
            elif ext == ".md":
                loader = UnstructuredMarkdownLoader(local_temp_path)
            else:  # default text loader
                loader = TextLoader(local_temp_path, encoding="utf-8")

            logger.info(f"Task {task_id}: loading document content")
            documents = loader.load()
            logger.info(f"Task {task_id}: document loaded")

            logger.info(f"Task {task_id}: splitting into chunks")
            use_pc = (
                bool(kb_row and kb_row.parent_child_chunking)
                or settings.RAG_PARENT_CHILD_INGEST
            )
            chunks, parent_rows_spec = split_documents_for_kb_ingest(
                documents,
                kb_id=kb_id,
                file_name=file_name,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
                use_parent_child=use_pc,
                parent_chunk_size=parent_chunk_size,
                parent_chunk_overlap=parent_chunk_overlap,
                child_chunk_size=child_chunk_size,
                child_chunk_overlap=child_chunk_overlap,
            )
            if use_pc:
                logger.info(
                    f"Task {task_id}: parent-child parents={len(parent_rows_spec)} children={len(chunks)}"
                )
            else:
                logger.info(f"Task {task_id}: split into {len(chunks)} chunks")

            if uid is None:
                raise Exception("Cannot resolve KB owner; cannot load embedding config")

            try:
                rt = load_ai_runtime_for_user(db, uid)
            except AiRuntimeNotConfigured as e:
                raise Exception(e.detail) from e
            tok = set_ai_runtime_token(rt)
            try:
                # 3. Create vector store
                logger.info(f"Task {task_id}: initializing vector store")
                embeddings = EmbeddingsFactory.create()

                vector_store = VectorStoreFactory.create(
                    collection_name=f"kb_{kb_id}",
                    embedding_function=embeddings,
                )

                # 4. Move temp file to permanent storage
                permanent_path = f"kb_{kb_id}/{file_name}"
                try:
                    logger.info(f"Task {task_id}: moving file to permanent storage")
                    # Copy to permanent path
                    source = CopySource(settings.MINIO_BUCKET_NAME, temp_path)
                    minio_client.copy_object(
                        bucket_name=settings.MINIO_BUCKET_NAME,
                        object_name=permanent_path,
                        source=source,
                    )
                    logger.info(f"Task {task_id}: file moved to permanent storage")
                    # Delete MinIO temp object after successful commit,
                    # avoid races with cleanup/retry while temp path still needed.
                except MinioException as e:
                    error_msg = f"Failed to move file to permanent storage:{str(e)}"
                    logger.error(f"Task {task_id}：{error_msg}")
                    raise Exception(error_msg)

                # 5. Create document record
                logger.info(f"Task {task_id}: creating document record")
                document = Document(
                    file_name=file_name,
                    file_path=permanent_path,
                    file_hash=task.document_upload.file_hash,
                    file_size=task.document_upload.file_size,
                    content_type=task.document_upload.content_type,
                    knowledge_base_id=kb_id,
                )
                db.add(document)
                db.commit()
                db.refresh(document)
                logger.info(f"Task {task_id}: document record id {document.id}")

                # Link task to document early (previously only on completed,
                # processing_tasks empty during run)
                task.document_id = document.id  # type: ignore
                db.commit()

                # 5b. Parent-child: parents in DB only, not embedded
                if parent_rows_spec:
                    logger.info(
                        f"Task {task_id}: writing {len(parent_rows_spec)} parent rows (no vectors)"
                    )
                    for ps in parent_rows_spec:
                        pid = ps["id"]
                        pmeta = dict(ps["meta"])
                        pmeta["document_id"] = document.id
                        doc_chunk = DocumentChunk(
                            id=pid,
                            document_id=document.id,
                            kb_id=kb_id,
                            file_name=file_name,
                            chunk_metadata={
                                "page_content": ps["page_content"],
                                **pmeta,
                            },
                            hash=hashlib.sha256(
                                (ps["page_content"] + str(pmeta)).encode()
                            ).hexdigest(),
                        )
                        db.add(doc_chunk)
                    db.commit()

                # 6. Store document chunks
                logger.info(f"Task {task_id}: storing chunks")
                vector_chunk_ids: List[str] = []
                for i, chunk in enumerate(chunks):
                    # Unique chunk id including index
                    chunk_id = hashlib.sha256(
                        f"{kb_id}:{file_name}:{i}:{chunk.page_content}".encode()
                    ).hexdigest()
                    vector_chunk_ids.append(chunk_id)

                    chunk.metadata["source"] = file_name
                    chunk.metadata["kb_id"] = kb_id
                    chunk.metadata["document_id"] = document.id
                    chunk.metadata["chunk_id"] = chunk_id

                    doc_chunk = DocumentChunk(
                        id=chunk_id,  # chunk id field
                        document_id=document.id,
                        kb_id=kb_id,
                        file_name=file_name,
                        chunk_metadata={
                            "page_content": chunk.page_content,
                            **chunk.metadata,
                        },
                        hash=hashlib.sha256(
                            (chunk.page_content + str(chunk.metadata)).encode()
                        ).hexdigest(),
                    )
                    db.add(doc_chunk)
                    if i > 0 and i % 100 == 0:
                        logger.info(f"Task {task_id}: stored {i} chunks")
                        db.commit()  # commit every 100 rows

                # 7. Add to vector store (ids match document_chunks for delete)
                logger.info(f"Task {task_id}: adding chunks to vector store")
                vector_store.add_documents(chunks, ids=vector_chunk_ids)
                # persist() not needed in current version
                logger.info(f"Task {task_id}: chunks added to vector store")
            finally:
                reset_ai_runtime_token(tok)

            # 8. Update task status
            logger.info(f"Task {task_id}: setting task status to completed")
            task.status = "completed"  # type: ignore

            # 9. Update upload status
            upload = task.document_upload  # via ORM relationship
            if upload:
                logger.info(f"Task {task_id}: setting upload status to completed")
                upload.status = "completed"

            db.commit()
            logger.info(f"Task {task_id}: processing completed")

            try:
                logger.info(f"Task {task_id}: deleting MinIO temp object (done)")
                minio_client.remove_object(
                    bucket_name=settings.MINIO_BUCKET_NAME, object_name=temp_path
                )
                logger.info(f"Task {task_id}: MinIO temp object deleted")
            except Exception as e:
                logger.warning(
                    f"Task {task_id}: failed to delete MinIO temp (cleanup later):{e}"
                )

        finally:
            # Clean local temp file
            try:
                if os.path.exists(local_temp_path):
                    logger.info(f"Task {task_id}: cleaning local temp")
                    os.remove(local_temp_path)
                    logger.info(f"Task {task_id}：Cleaned local temp file")
            except Exception as e:
                logger.warning(f"Task {task_id}: failed to clean local temp:{str(e)}")

    except Exception as e:
        logger.error(f"Task {task_id}: error processing document:{str(e)}")
        logger.error(f"Task {task_id}: stack trace:{traceback.format_exc()}")
        task.status = "failed"  # type: ignore
        task.error_message = str(e)  # type: ignore
        db.commit()

        # Clean temp files
        try:
            logger.info(f"Task {task_id}: cleaning temp after error")
            minio_client.remove_object(
                bucket_name=settings.MINIO_BUCKET_NAME, object_name=temp_path
            )
            logger.info(f"Task {task_id}: cleaned temp after error")
        except Exception as e:
            logger.warning(f"Task {task_id}: could not clean temp after error:{e}")
    finally:
        # Close DB session if we created it
        if should_close_db and db:
            db.close()


async def process_document_background(
    temp_path: str,
    file_name: str,
    kb_id: int,
    task_id: int,
    db: Session = None,
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
    user_id: Optional[int] = None,
    *,
    parent_chunk_size: Optional[int] = None,
    parent_chunk_overlap: Optional[int] = None,
    child_chunk_size: Optional[int] = None,
    child_chunk_overlap: Optional[int] = None,
) -> None:
    """Run heavy sync work in thread pool to avoid blocking asyncio."""
    await asyncio.to_thread(
        _process_document_background_sync,
        temp_path,
        file_name,
        kb_id,
        task_id,
        db,
        chunk_size,
        chunk_overlap,
        user_id,
        parent_chunk_size,
        parent_chunk_overlap,
        child_chunk_size,
        child_chunk_overlap,
    )
