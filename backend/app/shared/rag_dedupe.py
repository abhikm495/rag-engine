"""
Retrieval result deduplication
==============================
Duplicate vector points for the same chunk (e.g. stale ids) can surface the same passage
multiple times; keep the first hit per chunk_id (or fallback key).

After parent-child expansion, several child hits share parent text but different chunk_ids;
merge by parent_chunk_id (see _doc_dedupe_key).
"""

from typing import Any, List, Tuple


def dedupe_retrieved_documents(docs: List[Any]) -> List[Any]:
    """Deduplicate LangChain Documents by chunk_id / content; preserve order."""
    seen: set = set()
    out: List[Any] = []
    for doc in docs:
        key = _doc_dedupe_key(doc)
        if key in seen:
            continue
        seen.add(key)
        out.append(doc)
    return out


def dedupe_scored_pairs(
    pairs: List[Tuple[Any, float]],
) -> List[Tuple[Any, float]]:
    """Deduplicate (document, score) pairs; keep first score per key."""
    seen: set = set()
    out: List[Tuple[Any, float]] = []
    for doc, score in pairs:
        key = _doc_dedupe_key(doc)
        if key in seen:
            continue
        seen.add(key)
        out.append((doc, score))
    return out


def _doc_dedupe_key(doc: Any) -> tuple:
    """Dedup key for a LangChain Document."""
    md = dict(getattr(doc, "metadata", None) or {})
    if md.get("expanded_from_child") and md.get("parent_chunk_id"):
        return ("parent", str(md["parent_chunk_id"]).strip())
    cid = md.get("chunk_id")
    if cid:
        return ("cid", str(cid))
    content = getattr(doc, "page_content", "") or ""
    return ("fb", md.get("source"), content)