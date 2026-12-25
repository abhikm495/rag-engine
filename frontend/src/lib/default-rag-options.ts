/**
 * Matches backend RagPipelineOptions defaults (native behavior when rag_options is omitted).
 */
import type { RagPipelineOptions } from "@/lib/api/types";

export const DEFAULT_RAG_PIPELINE_OPTIONS: RagPipelineOptions = {
  top_k: 4,
  query_rewrite: false,
  multi_kb: false,
  hybrid: false,
  multi_route: false,
  rerank: false,
  parent_child: false,
  hybrid_vector_weight: 0.5,
};
