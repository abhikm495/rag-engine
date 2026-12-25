"""
RAG pipeline options (shared by chat SSE and evaluation tasks)
==============================================================
Frontend toggles align with API body; defaults are off except native vector retrieval + top_k.
"""

from pydantic import BaseModel, Field


class RagPipelineOptions(BaseModel):
    """Pluggable module switches; omitted capabilities are no-op."""

    top_k: int = Field(default=4, ge=1, le=100, description="Chunks used for generation and citations")

    query_rewrite: bool = Field(
        default=False,
        description="History-aware query rewrite (pre-retrieval transformation)",
    )
    multi_kb: bool = Field(
        default=False,
        description="Search each linked KB collection and merge; when off, use first KB with vectors",
    )
    hybrid: bool = Field(
        default=False,
        description="Dense vectors + BM25 sparse retrieval fused with RRF",
    )
    multi_route: bool = Field(
        default=False,
        description="Multi-query: LLM sub-queries retrieved in parallel then merged",
    )
    rerank: bool = Field(
        default=False,
        description="Cross-encoder rerank after retrieval (FlashRank)",
    )
    parent_child: bool = Field(
        default=False,
        description="Expand child hits to parent full text when metadata has parent_chunk_id",
    )

    rerank_top_n: int | None = Field(
        default=None,
        ge=1,
        le=200,
        description="Candidates before rerank; default max(top_k*4, 16)",
    )
    hybrid_vector_weight: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Vector weight in RRF when hybrid fusion is symmetric",
    )