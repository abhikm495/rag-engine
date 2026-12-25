"""
Knowledge base models
=====================
KnowledgeBase, Document, DocumentChunk, DocumentUpload, ProcessingTask.

Ingest pipeline tables:
1. Upload → DocumentUpload, file in MinIO temp path
2. Background job → ProcessingTask (pending)
3. Parse, chunk, embed → Document + DocumentChunk
4. Done → ProcessingTask and DocumentUpload marked completed
"""

from sqlalchemy import Column, Integer, String, ForeignKey, Text, DateTime, JSON, BigInteger, TIMESTAMP, text, Boolean
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.orm import relationship
from app.models.base import Base, TimestampMixin, BEIJING_TZ
from datetime import datetime
import sqlalchemy as sa


class KnowledgeBase(Base, TimestampMixin):
    """
    Knowledge base — a collection of documents; one vector collection per KB.

    Fields include parent_child_chunking (only child chunks in vector store when enabled).
    """
    __tablename__ = "knowledge_bases"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(LONGTEXT)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    parent_child_chunking = Column(
        Boolean, nullable=False, default=False, server_default=text("0")
    )

    documents = relationship("Document", back_populates="knowledge_base", cascade="all, delete-orphan")
    user = relationship("User", back_populates="knowledge_bases")
    processing_tasks = relationship("ProcessingTask", back_populates="knowledge_base")
    chunks = relationship("DocumentChunk", back_populates="knowledge_base", cascade="all, delete-orphan")
    document_uploads = relationship("DocumentUpload", back_populates="knowledge_base", cascade="all, delete-orphan")


class Document(Base, TimestampMixin):
    """
    Processed document stored in the vector database.

    file_path: MinIO key, e.g. kb_1/document.pdf
    file_hash: SHA-256 for dedup and change detection
    """
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    file_path = Column(String(255), nullable=False)
    file_name = Column(String(255), nullable=False)
    file_size = Column(BigInteger, nullable=False)
    content_type = Column(String(100), nullable=False)
    file_hash = Column(String(64), index=True)
    knowledge_base_id = Column(Integer, ForeignKey("knowledge_bases.id"), nullable=False)

    knowledge_base = relationship("KnowledgeBase", back_populates="documents")
    processing_tasks = relationship(
        "ProcessingTask",
        back_populates="document",
        order_by="ProcessingTask.id",
    )
    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")

    __table_args__ = (
        sa.UniqueConstraint('knowledge_base_id', 'file_name', name='uq_kb_file_name'),
    )


class DocumentUpload(Base):
    """
    Temporary upload record before processing completes.

    temp_path: MinIO temp key; status pending / completed; error_message on failure
    """
    __tablename__ = "document_uploads"

    id = Column(Integer, primary_key=True, index=True)
    knowledge_base_id = Column(Integer, ForeignKey("knowledge_bases.id", ondelete="CASCADE"), nullable=False)
    file_name = Column(String(255), nullable=False)
    file_hash = Column(String(255), nullable=False)
    file_size = Column(BigInteger, nullable=False)
    content_type = Column(String(255), nullable=False)
    temp_path = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(BEIJING_TZ))
    status = Column(String(255), nullable=False, server_default="pending")
    error_message = Column(Text)

    knowledge_base = relationship("KnowledgeBase", back_populates="document_uploads")


class ProcessingTask(Base):
    """
    Background document processing job.

    Status: pending → processing → completed / failed
    document_id or document_upload_id is set depending on reprocess vs new upload
    """
    __tablename__ = "processing_tasks"

    id = Column(Integer, primary_key=True, index=True)
    knowledge_base_id = Column(Integer, ForeignKey("knowledge_bases.id"))
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=True)
    document_upload_id = Column(Integer, ForeignKey("document_uploads.id"), nullable=True)
    status = Column(String(50), default="pending")
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(BEIJING_TZ))
    updated_at = Column(DateTime, default=lambda: datetime.now(BEIJING_TZ), onupdate=lambda: datetime.now(BEIJING_TZ))

    knowledge_base = relationship("KnowledgeBase", back_populates="processing_tasks")
    document = relationship("Document", back_populates="processing_tasks")
    document_upload = relationship("DocumentUpload", backref="processing_tasks")


class DocumentChunk(Base, TimestampMixin):
    """
    Text chunk row; embeddings live in the vector store.

    id: derived hash from kb, file name, index, content
    hash: row hash for incremental diff (content + metadata)
    chunk_metadata: JSON including LangChain page_content metadata
    """
    __tablename__ = "document_chunks"

    id = Column(String(64), primary_key=True)
    kb_id = Column(Integer, ForeignKey("knowledge_bases.id"), nullable=False)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False)
    file_name = Column(String(255), nullable=False)
    chunk_metadata = Column(JSON, nullable=True)
    hash = Column(String(64), nullable=False, index=True)

    knowledge_base = relationship("KnowledgeBase", back_populates="chunks")
    document = relationship("Document", back_populates="chunks")

    __table_args__ = (
        sa.Index('idx_kb_file_name', 'kb_id', 'file_name'),
    )