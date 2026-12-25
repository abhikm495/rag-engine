"""
RAG orchestrator
================
Chains pre-retrieval → retrieval → post-retrieval per LangChain RAG tutorials:
query rewrite and multi-query are pre-retrieval; vector/hybrid is core; parent-child and rerank are post.
"""

from __future__ import annotations

import logging
from typing import AsyncIterator, Tuple

from app.modules.chat.rag.context import RagContext
from app.modules.chat.rag.modules_impl import (
    apply_multi_route,
    apply_parent_child_expand,
    apply_query_rewrite,
    apply_rerank,
    run_dense_and_hybrid_retrieval,
)

logger = logging.getLogger(__name__)


class RagOrchestrator:
    """Run the pluggable pipeline from RagContext.options."""

    @staticmethod
    async def iter_retrieval_pipeline(
        ctx: RagContext,
    ) -> AsyncIterator[Tuple[str, str]]:
        """
        Run pipeline stages; yield (step_id, label) before each enabled stage for SSE.
        Only emit steps for enabled modules.
        """
        opts = ctx.options
        if opts.query_rewrite:
            yield (
                "query_preprocess",
                "Query preprocessing (history-aware rewrite, multi-route prep)…",
            )
        await apply_query_rewrite(ctx)
        if opts.multi_route:
            yield ("multi_route", "Multi-query expansion and merge…")
        await apply_multi_route(ctx)
        if not ctx.retrieval_queries:
            ctx.retrieval_queries = [ctx.retrieval_query or ctx.query]
        if opts.hybrid and opts.multi_kb:
            retrieval_label = (
                "Embedding query → dense + BM25 keyword retrieval across knowledge bases…"
            )
        elif opts.hybrid:
            retrieval_label = (
                "Embedding query → dense + BM25 hybrid retrieval…"
            )
        elif opts.multi_kb:
            retrieval_label = (
                "Embedding query → dense similarity retrieval across knowledge bases…"
            )
        else:
            retrieval_label = "Embedding query → dense similarity retrieval (Chroma)…"
        yield ("vector_retrieval", retrieval_label)
        run_dense_and_hybrid_retrieval(ctx)
        if opts.parent_child:
            yield ("parent_child", "Parent-child chunk expand and align…")
        apply_parent_child_expand(ctx)
        if opts.rerank:
            yield ("rerank", "Rerank and truncate to top_k…")
        apply_rerank(ctx)
        logger.info(
            "RAG pipeline finished: top_k=%s chunks=%d options=%s",
            ctx.options.top_k,
            len(ctx.retrieved_docs),
            ctx.options.model_dump(),
        )

    @staticmethod
    async def run_retrieval_pipeline(ctx: RagContext) -> None:
        """Run pipeline without progress events (legacy callers)."""
        async for _ in RagOrchestrator.iter_retrieval_pipeline(ctx):
            pass