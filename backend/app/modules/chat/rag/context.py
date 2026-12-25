"""
RAG pipeline context
====================
Mutable state across modules: pre-retrieval sets retrieval_queries / retrieval_query;
post-retrieval sets retrieved_docs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List

from sqlalchemy.orm import Session

from app.models.knowledge import KnowledgeBase
from app.schemas.rag_pipeline import RagPipelineOptions


@dataclass
class RagContext:
    """Context for one user question through the RAG pipeline."""

    query: str
    messages: dict
    chat_history: list
    knowledge_base_ids: List[int]
    db: Session
    knowledge_bases: List[KnowledgeBase]
    kb_ids_for_store: List[int]
    vector_stores: List[Any]

    options: RagPipelineOptions

    retrieval_query: str = ""
    retrieval_queries: List[str] = field(default_factory=list)

    retrieved_docs: List[Any] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.retrieval_query:
            self.retrieval_query = self.query