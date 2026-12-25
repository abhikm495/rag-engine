"""
Knowledge base aggregated data access
==================
Queries for KnowledgeBase, Document, DocumentChunk, DocumentUpload, ProcessingTask;
All methods enforce user_id / KB ownership to avoid duplicated SQL in routes.
"""

from __future__ import annotations

from typing import List, Optional, Sequence

from sqlalchemy import delete, func, text
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.chat import chat_knowledge_bases
from app.models.evaluation import EvaluationTask
from app.models.knowledge import (
    Document,
    DocumentChunk,
    DocumentUpload,
    KnowledgeBase,
    ProcessingTask,
)


class KnowledgeRepository:
    """Knowledge domain repository; service owns commit/rollback."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_owned_kb(self, kb_id: int, user_id: int) -> Optional[KnowledgeBase]:
        """Get KB by id and user_id; None if missing."""
        return (
            self.db.query(KnowledgeBase)
            .filter(KnowledgeBase.id == kb_id, KnowledgeBase.user_id == user_id)
            .first()
        )

    def list_owned_kbs(
        self, user_id: int, skip: int = 0, limit: int = 100
    ) -> List[KnowledgeBase]:
        """Paginated KB list for user."""
        return (
            self.db.query(KnowledgeBase)
            .filter(KnowledgeBase.user_id == user_id)
            .offset(skip)
            .limit(limit)
            .all()
        )

    def get_kb_detail_loaded(self, kb_id: int, user_id: int) -> Optional[KnowledgeBase]:
        """Detail: eager-load documents and processing_tasks."""
        return (
            self.db.query(KnowledgeBase)
            .options(
                joinedload(KnowledgeBase.documents).joinedload(
                    Document.processing_tasks
                )
            )
            .filter(KnowledgeBase.id == kb_id, KnowledgeBase.user_id == user_id)
            .first()
        )

    def list_pending_upload_tasks_for_kb(self, kb_id: int) -> List[ProcessingTask]:
        """Pending/processing upload tasks without document_id for KB detail."""
        return (
            self.db.query(ProcessingTask)
            .options(joinedload(ProcessingTask.document_upload))
            .filter(
                ProcessingTask.knowledge_base_id == kb_id,
                ProcessingTask.document_id.is_(None),
                ProcessingTask.status.in_(["pending", "processing"]),
            )
            .all()
        )

    def find_document_by_name_and_hash(
        self, kb_id: int, file_name: str, file_hash: str
    ) -> Optional[Document]:
        """Dedup upload by file name and hash in same KB."""
        return (
            self.db.query(Document)
            .filter(
                Document.file_name == file_name,
                Document.file_hash == file_hash,
                Document.knowledge_base_id == kb_id,
            )
            .first()
        )

    def find_document_by_filename_in_kb(
        self, kb_id: int, file_name: str
    ) -> Optional[Document]:
        """Find document by file name in KB (unique constraint)."""
        if not file_name:
            return None
        return (
            self.db.query(Document)
            .filter(
                Document.knowledge_base_id == kb_id,
                Document.file_name == file_name,
            )
            .first()
        )

    def get_document_owned(
        self, kb_id: int, doc_id: int, user_id: int
    ) -> Optional[Document]:
        """Document must be in KB owned by user_id."""
        return (
            self.db.query(Document)
            .join(KnowledgeBase)
            .filter(
                Document.id == doc_id,
                Document.knowledge_base_id == kb_id,
                KnowledgeBase.user_id == user_id,
            )
            .first()
        )

    def get_upload_owned(
        self, kb_id: int, upload_id: int, user_id: int
    ) -> Optional[DocumentUpload]:
        """Validate upload record ownership."""
        return (
            self.db.query(DocumentUpload)
            .join(KnowledgeBase)
            .filter(
                DocumentUpload.id == upload_id,
                DocumentUpload.knowledge_base_id == kb_id,
                KnowledgeBase.user_id == user_id,
            )
            .first()
        )

    def get_document_for_delete(
        self, kb_id: int, doc_id: int, user_id: int
    ) -> Optional[Document]:
        """Load row before delete (same as get_document_owned)."""
        return self.get_document_owned(kb_id, doc_id, user_id)

    def list_chunk_id_strings(self, document_id: int) -> List[str]:
        """All chunk ids for document for vector delete."""
        rows = (
            self.db.query(DocumentChunk.id)
            .filter(DocumentChunk.document_id == document_id)
            .all()
        )
        return [str(row[0]) for row in rows]

    def delete_processing_tasks_for_document(self, document_id: int) -> None:
        """Delete processing tasks for document without commit."""
        self.db.query(ProcessingTask).filter(
            ProcessingTask.document_id == document_id,
        ).delete(synchronize_session=False)

    def count_chunks(self, document_id: int) -> int:
        """Chunk count for document."""
        return (
            self.db.query(func.count(DocumentChunk.id))
            .filter(DocumentChunk.document_id == document_id)
            .scalar()
            or 0
        )

    def count_parent_chunks(self, document_id: int) -> int:
        """Parent chunk count where chunk_metadata.is_parent is true."""
        # MySQL JSON: compare boolean true with CAST('true' AS JSON)
        q = text(
            """
            SELECT COUNT(*) FROM document_chunks
            WHERE document_id = :did
            AND chunk_metadata IS NOT NULL
            AND JSON_EXTRACT(chunk_metadata, '$.is_parent') = CAST('true' AS JSON)
            """
        )
        r = self.db.execute(
            q, {"did": document_id}
        ).scalar()  # first column of first row (count)
        return int(r or 0)

    def get_uploads_by_ids(self, upload_ids: Sequence[int]) -> List[DocumentUpload]:
        """Batch get uploads by id (caller must validate ownership)."""
        if not upload_ids:
            return []
        return (
            self.db.query(DocumentUpload)
            .filter(DocumentUpload.id.in_(upload_ids))
            .all()
        )

    def add_processing_tasks(self, tasks: List[ProcessingTask]) -> None:
        """Add tasks to session; caller commits."""
        self.db.add_all(tasks)

    def list_running_upload_ids_subquery(self):
        """
        Upload ids protected during cleanup: upload still pending and task pending/processing.
        Completed uploads or finished/failed tasks are excluded.
        """
        return (
            self.db.query(ProcessingTask.document_upload_id)
            .join(
                DocumentUpload,
                ProcessingTask.document_upload_id == DocumentUpload.id,
            )
            .filter(
                ProcessingTask.document_upload_id.isnot(None),
                ProcessingTask.status.in_(["pending", "processing"]),
                DocumentUpload.status == "pending",
            )
            .distinct()
        )

    def list_uploads_eligible_for_cleanup(
        self, protected_upload_ids_subq
    ) -> List[DocumentUpload]:
        """Uploads eligible for cleanup outside protected pending set."""
        return (
            self.db.query(DocumentUpload)
            .filter(~DocumentUpload.id.in_(protected_upload_ids_subq))
            .all()
        )

    def delete_tasks_for_upload_ids(self, upload_ids: Sequence[int]) -> int:
        """Delete processing tasks for upload ids."""
        if not upload_ids:
            return 0
        return (
            self.db.query(ProcessingTask)
            .filter(ProcessingTask.document_upload_id.in_(upload_ids))
            .delete(synchronize_session=False)
        )

    def delete_orphan_processing_tasks(self) -> int:
        """Orphan tasks with no upload or document id."""
        return (
            self.db.query(ProcessingTask)
            .filter(
                ProcessingTask.document_upload_id.is_(None),
                ProcessingTask.document_id.is_(None),
            )
            .delete(synchronize_session=False)
        )

    def delete_upload_row(self, upload: DocumentUpload) -> None:
        """Delete upload row from session."""
        self.db.delete(upload)

    def get_processing_tasks_for_kb(
        self, kb_id: int, task_ids: Sequence[int]
    ) -> List[ProcessingTask]:
        """Processing tasks by ids for KB status polling."""
        if not task_ids:
            return []
        return (
            self.db.query(ProcessingTask)
            .options(
                selectinload(ProcessingTask.document_upload),
                selectinload(ProcessingTask.document),
            )
            .filter(
                ProcessingTask.id.in_(task_ids),
                ProcessingTask.knowledge_base_id == kb_id,
            )
            .all()
        )

    def unlink_kb_from_chats(self, kb_id: int) -> None:
        """Unlink KB from chats before delete."""
        self.db.execute(
            delete(chat_knowledge_bases).where(
                chat_knowledge_bases.c.knowledge_base_id == kb_id
            )
        )

    def nullify_evaluation_tasks_kb(self, kb_id: int) -> None:
        """Null evaluation task KB fk before delete."""
        self.db.query(EvaluationTask).filter(
            EvaluationTask.knowledge_base_id == kb_id
        ).update({EvaluationTask.knowledge_base_id: None}, synchronize_session=False)

    def delete_kb_row(self, kb: KnowledgeBase) -> None:
        """Delete KB ORM row (cascade); caller commits."""
        self.db.delete(kb)
