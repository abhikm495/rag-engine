"""
Shared knowledge-base vector retrieval
======================================
Used by console retrieval test and similar entry points.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.core.exceptions import ResourceNotFoundError
from app.modules.knowledge.repository import KnowledgeRepository
from app.shared.ai_runtime_scope import ai_runtime_scope
from app.shared.embedding.embedding_factory import EmbeddingsFactory
from app.shared.rag_dedupe import dedupe_scored_pairs
from app.shared.vector_store import VectorStoreFactory

logger = logging.getLogger(__name__)


def kb_similarity_search(
    db: Session,
    user_id: int,
    kb_id: int,
    query: str,
    top_k: int,
    *,
    not_found_detail: str | None = None,
) -> Dict[str, Any]:
    """
    Similarity search on a KB; returns {\"results\": [{content, metadata, score}, ...]}.

    ResourceNotFoundError when KB missing or not owned; default detail if not_found_detail omitted.
    """
    repo = KnowledgeRepository(db)
    if repo.get_owned_kb(kb_id, user_id) is None:
        raise ResourceNotFoundError(
            not_found_detail or f"Knowledge base {kb_id} not found"
        )

    with ai_runtime_scope(db, user_id):
        embeddings = EmbeddingsFactory.create()
        vector_store = VectorStoreFactory.create(
            collection_name=f"kb_{kb_id}",
            embedding_function=embeddings,
        )
        pairs = vector_store.similarity_search_with_score(query, k=top_k)
        pairs = dedupe_scored_pairs(pairs)

    out: List[Dict[str, Any]] = []
    for doc, score in pairs:
        out.append(
            {
                "content": doc.page_content,  # type: ignore[union-attr]
                "metadata": doc.metadata,  # type: ignore[union-attr]
                "score": float(score),
            }
        )
    return {"results": out}


def kb_similarity_search_safe(
    db: Session,
    user_id: int,
    kb_id: int,
    query: str,
    top_k: int,
    *,
    not_found_detail: str | None = None,
) -> Dict[str, Any]:
    """Same as kb_similarity_search; unexpected errors propagate for route 500 mapping."""
    try:
        return kb_similarity_search(
            db, user_id, kb_id, query, top_k, not_found_detail=not_found_detail
        )
    except ResourceNotFoundError:
        raise
    except Exception as e:
        logger.error("kb_similarity_search error: %s", e, exc_info=True)
        raise