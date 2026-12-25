"""
Knowledge base Pydantic models
==============================
"""

from typing import Any, Dict, Optional, List
from datetime import datetime
from pydantic import BaseModel


class KnowledgeBaseBase(BaseModel):
    """Knowledge base base fields."""

    name: str
    description: Optional[str] = None
    # Parent-child ingest: parents in MySQL only, children embedded; enable parent-child expand in chat separately
    parent_child_chunking: bool = False


class KnowledgeBaseCreate(KnowledgeBaseBase):
    """Create knowledge base."""

    pass


class KnowledgeBaseUpdate(KnowledgeBaseBase):
    """Update knowledge base."""

    pass


class DocumentBase(BaseModel):
    """Document base fields."""

    file_name: str
    file_path: str
    file_hash: str
    file_size: int
    content_type: str


class DocumentCreate(DocumentBase):
    """Create document."""

    knowledge_base_id: int


class DocumentUploadBase(BaseModel):
    """Upload record fields."""

    file_name: str
    file_hash: str
    file_size: int
    content_type: str
    temp_path: str
    status: str = "pending"
    error_message: Optional[str] = None


class DocumentUploadCreate(DocumentUploadBase):
    """Create upload record."""

    knowledge_base_id: int


class DocumentUploadResponse(DocumentUploadBase):
    """Upload record response."""

    id: int
    created_at: datetime

    class Config:
        from_attributes = True


class ProcessingTaskBase(BaseModel):
    """Processing task base fields."""

    status: str
    error_message: Optional[str] = None


class ProcessingTaskCreate(ProcessingTaskBase):
    """Create processing task."""

    document_id: int
    knowledge_base_id: int


class ProcessingTask(ProcessingTaskBase):
    """Processing task response."""

    id: int
    document_id: Optional[int] = None
    knowledge_base_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DocumentResponse(DocumentBase):
    """Document API response with processing tasks."""

    id: int
    knowledge_base_id: int
    created_at: datetime
    updated_at: datetime
    processing_tasks: List[ProcessingTask] = []
    chunk_count: Optional[int] = None
    parent_chunk_count: Optional[int] = None
    child_chunk_count: Optional[int] = None
    parent_child_chunking: bool = False

    class Config:
        from_attributes = True


class PendingUploadTaskResponse(BaseModel):
    """In-flight upload task before document_id is set."""

    task_id: int
    status: str
    file_name: str
    error_message: Optional[str] = None


class KnowledgeBaseResponse(KnowledgeBaseBase):
    """Knowledge base response with documents."""

    id: int
    user_id: int
    created_at: datetime
    updated_at: datetime
    documents: List[DocumentResponse] = []
    pending_upload_tasks: List[PendingUploadTaskResponse] = []

    class Config:
        from_attributes = True


class PreviewRequest(BaseModel):
    """Chunk preview request."""

    document_ids: List[int]
    chunk_size: int = 1000
    chunk_overlap: int = 200
    parent_chunk_size: Optional[int] = None
    parent_chunk_overlap: Optional[int] = None
    child_chunk_size: Optional[int] = None
    child_chunk_overlap: Optional[int] = None


class ProcessDocumentsRequest(BaseModel):
    """Process (ingest) documents: upload results + chunk params matching preview."""

    upload_results: List[Dict[str, Any]]
    chunk_size: int = 1000
    chunk_overlap: int = 200
    parent_chunk_size: Optional[int] = None
    parent_chunk_overlap: Optional[int] = None
    child_chunk_size: Optional[int] = None
    child_chunk_overlap: Optional[int] = None


class TestRetrievalRequest(BaseModel):
    """Console retrieval test request."""

    query: str
    kb_id: int
    top_k: int


class BatchDeleteDocumentsRequest(BaseModel):
    """Batch delete documents."""

    document_ids: List[int]


class ChunkDetailResponse(BaseModel):
    """Citation detail: one chunk and owning document (for in-chat navigation)."""

    id: str
    kb_id: int
    document_id: int
    file_name: str
    chunk_metadata: Optional[Dict[str, Any]] = None
    document_file_path: Optional[str] = None
    parent_child_chunking: bool = False
    parent_chunk_id: Optional[str] = None
    parent_page_content: Optional[str] = None