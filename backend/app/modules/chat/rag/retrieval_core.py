"""
RAG retrieval core (native + hybrid + multi-KB + multi-query merge)
===================================================================
Aligns with LangChain retriever composition and hybrid search: RRF when vectors + BM25.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from typing import Any, Dict, List, Sequence, Tuple

from langchain_core.documents import Document
from sqlalchemy.orm import Session

from app.models.knowledge import DocumentChunk
from app.shared.rag_dedupe import dedupe_retrieved_documents

logger = logging.getLogger(__name__)


def _doc_key(doc: Any) -> tuple:
    """Dedup key for a LangChain Document."""
    md = dict(getattr(doc, "metadata", None) or {})
    cid = md.get("chunk_id")
    if cid:
        return ("cid", str(cid))
    return ("fb", md.get("source"), getattr(doc, "page_content", "") or "")


def reciprocal_rank_fusion(
    ranked_lists: List[List[Any]],
    k: int = 60,
    weights: List[float] | None = None,
) -> List[Any]:
    """
    RRF: fuse multiple ranked lists.
    score(d) = sum_i w_i * 1/(k + rank_i(d)); missing lists contribute 0.
    """
    if not ranked_lists:
        return []
    if weights is None:
        weights = [1.0] * len(ranked_lists)
    scores: Dict[tuple, float] = defaultdict(float)
    best_doc: Dict[tuple, Any] = {}
    for weight, lst in zip(weights, ranked_lists):
        for rank, doc in enumerate(lst):
            key = _doc_key(doc)
            scores[key] += weight * (1.0 / (k + rank + 1))
            if key not in best_doc:
                best_doc[key] = doc
    ordered = sorted(scores.keys(), key=lambda x: scores[x], reverse=True)
    return [best_doc[k] for k in ordered]


def _load_bm25_corpus(
    db: Session, kb_ids: Sequence[int]
) -> Tuple[List[str], List[List[str]], Dict[str, Document]]:
    """Return chunk_ids, tokenized corpus rows, id → Document."""
    if not kb_ids:
        return [], [], {}
    rows = db.query(DocumentChunk).filter(DocumentChunk.kb_id.in_(list(kb_ids))).all()
    chunk_ids: List[str] = []
    corpus_tokens: List[List[str]] = []
    id_to_doc: Dict[str, Document] = {}
    for row in rows:
        meta = row.chunk_metadata or {}
        text = meta.get("page_content") or ""
        if not text.strip():
            continue
        toks = _simple_tokenize(text)
        if not toks:
            continue
        cid = str(row.id)
        chunk_ids.append(cid)
        corpus_tokens.append(toks)
        md = dict(meta)  # type: ignore
        md["chunk_id"] = md.get("chunk_id", cid)  # type: ignore
        id_to_doc[cid] = Document(page_content=text, metadata=md)
    return chunk_ids, corpus_tokens, id_to_doc


def _simple_tokenize(text: str) -> List[str]:
    """Simple tokenizer for CJK and whitespace-separated text."""
    import re

    parts = re.split(r"[\s\u3000]+", text.strip())
    out: List[str] = []
    for p in parts:
        if len(p) > 1:
            out.append(p.lower())
        else:
            for ch in p:
                if ch.strip():
                    out.append(ch.lower())
    return out


def bm25_top_ids(
    query: str,
    corpus_tokens: List[List[str]],
    chunk_ids: List[str],
    top_n: int,
) -> List[str]:
    """BM25 retrieval."""
    try:
        from rank_bm25 import BM25Okapi
    except ImportError:
        logger.warning("rank_bm25 not installed; skipping BM25 branch")
        return []

    if not corpus_tokens or not chunk_ids or len(corpus_tokens) != len(chunk_ids):
        return []
    q_tokens = _simple_tokenize(query)
    if not q_tokens:
        return []
    bm25 = BM25Okapi(corpus_tokens)
    scores = bm25.get_scores(q_tokens)
    pairs = sorted(zip(chunk_ids, scores), key=lambda x: x[1], reverse=True)[:top_n]
    return [p[0] for p in pairs]


def vector_search_multi(
    vector_store_pairs: List[Tuple[int, Any]],
    query: str,
    k: int,
    multi_kb: bool,
) -> List[Any]:
    """Similarity search on one or more collections and merge."""
    stores = vector_store_pairs if multi_kb else vector_store_pairs[:1]
    merged: List[Any] = []
    for _kb_id, vs in stores:
        part = vs.similarity_search(query, k=k)
        merged.extend(part)
    return dedupe_retrieved_documents(merged)


def hybrid_fuse(
    db: Session,
    kb_ids: Sequence[int],
    query: str,
    vector_docs: List[Any],
    bm25_fetch: int,
    vec_weight: float,
) -> List[Any]:
    """RRF fusion of vector and BM25 hits."""
    chunk_ids, corpus_tokens, id_to_doc = _load_bm25_corpus(db, kb_ids)
    bm25_ids = bm25_top_ids(query, corpus_tokens, chunk_ids, bm25_fetch)
    bm25_docs = [id_to_doc[i] for i in bm25_ids if i in id_to_doc]

    vec_weight = max(0.01, min(1.0, vec_weight))
    sparse_weight = 1.0 - vec_weight
    s = vec_weight + sparse_weight
    w_vec = vec_weight / s
    w_sparse = sparse_weight / s

    fused = reciprocal_rank_fusion(
        [vector_docs, bm25_docs],
        weights=[w_vec, w_sparse],
    )
    return fused


def retrieve_for_context(
    db: Session,
    vector_store_pairs: List[Tuple[int, Any]],
    kb_ids_for_corpus: List[int],
    queries: List[str],
    multi_kb: bool,
    top_k: int,
    hybrid: bool,
    hybrid_vector_weight: float,
) -> List[Any]:
    """
    Full retrieval: multi- or single-query, optional hybrid, dedupe, truncate for rerank.
    """
    fetch_k = max(top_k * 3, top_k + 8) if hybrid else max(top_k * 2, top_k + 4)

    all_docs: List[Any] = []
    for q in queries:
        q = (q or "").strip()
        if not q:
            continue

        vec_part = vector_search_multi(vector_store_pairs, q, fetch_k, multi_kb)

        if hybrid and kb_ids_for_corpus:
            fused = hybrid_fuse(
                db,
                kb_ids_for_corpus,
                q,
                vec_part,
                fetch_k,
                hybrid_vector_weight,
            )
            all_docs.extend(fused)
        else:
            all_docs.extend(vec_part)

    merged = dedupe_retrieved_documents(all_docs)

    return merged[: max(top_k * 4, top_k)]


def truncate_to_top_k(docs: List[Any], top_k: int) -> List[Any]:
    """Keep at most top_k documents."""
    return docs[:top_k] if len(docs) > top_k else docs