/**
 * Defaults aligned with backend schemas for placeholders and parsing.
 * @see backend/app/schemas/knowledge.py、document_processor.py、schemas/evaluation.py
 */

import type { RagPipelineOptions } from "@/lib/api/types";

export const DEFAULT_CHUNK_SIZE = 1000;
export const DEFAULT_CHUNK_OVERLAP = 200;

/** Parent-child chunking: defaults from 1000/200 when inputs are blank */
export const DEFAULT_PARENT_CHUNK_SIZE = 2000;
export const DEFAULT_PARENT_CHUNK_OVERLAP = 200;
export const DEFAULT_CHILD_CHUNK_SIZE = 500;
export const DEFAULT_CHILD_CHUNK_OVERLAP = 80;

/** Matches replace route query max (`routes_documents.replace_document_endpoint`) */
export const REPLACE_CHUNK_PARAM_MAX = 500_000;

/**
 * Parse replace-document chunk size (default 1000, range 1..REPLACE_CHUNK_PARAM_MAX).
 */
export function parseReplaceChunkSize(input: string): number {
  const t = input.trim();
  if (t === "") return DEFAULT_CHUNK_SIZE;
  const n = Number(t);
  if (!Number.isFinite(n)) return DEFAULT_CHUNK_SIZE;
  return Math.min(REPLACE_CHUNK_PARAM_MAX, Math.max(1, Math.floor(n)));
}

/**
 * Parse replace-document overlap (< chunk_size; blank uses default coordinated with chunk size).
 */
export function parseReplaceChunkOverlap(input: string, chunkSize: number): number {
  const t = input.trim();
  const cap = Math.max(0, chunkSize - 1);
  if (t === "") {
    return Math.min(DEFAULT_CHUNK_OVERLAP, cap);
  }
  const n = Number(t);
  if (!Number.isFinite(n)) {
    return Math.min(DEFAULT_CHUNK_OVERLAP, cap);
  }
  return Math.min(
    cap,
    Math.min(REPLACE_CHUNK_PARAM_MAX, Math.max(0, Math.floor(n))),
  );
}
export const DEFAULT_TOP_K = 5;
/** Chat title prefix when blank (may include timestamp) */
export const DEFAULT_CHAT_TITLE_PREFIX = "New chat";

export function parseChunkSize(input: string): number {
  const t = input.trim();
  if (t === "") return DEFAULT_CHUNK_SIZE;
  const n = Number(t);
  if (!Number.isFinite(n)) return DEFAULT_CHUNK_SIZE;
  return Math.min(10_000, Math.max(100, Math.floor(n)));
}

export function parseChunkOverlap(input: string, chunkSize: number): number {
  const t = input.trim();
  if (t === "") return Math.min(DEFAULT_CHUNK_OVERLAP, chunkSize);
  const n = Number(t);
  if (!Number.isFinite(n)) return Math.min(DEFAULT_CHUNK_OVERLAP, chunkSize);
  return Math.min(chunkSize, Math.max(0, Math.floor(n)));
}

/** Parent-child: parent size (chars); blank uses DEFAULT_PARENT_CHUNK_SIZE */
export function parseParentChunkSizeForIngest(input: string): number {
  const t = input.trim();
  if (t === "") return DEFAULT_PARENT_CHUNK_SIZE;
  const n = Number(t);
  if (!Number.isFinite(n)) return DEFAULT_PARENT_CHUNK_SIZE;
  return Math.min(10_000, Math.max(400, Math.floor(n)));
}

export function parseParentChunkOverlapForIngest(
  input: string,
  parentChunkSize: number,
): number {
  const t = input.trim();
  const cap = Math.max(0, parentChunkSize - 1);
  if (t === "") {
    return Math.min(DEFAULT_PARENT_CHUNK_OVERLAP, cap);
  }
  const n = Number(t);
  if (!Number.isFinite(n)) {
    return Math.min(DEFAULT_PARENT_CHUNK_OVERLAP, cap);
  }
  return Math.min(cap, Math.max(0, Math.floor(n)));
}

/** Parent-child: child size (chars); blank uses DEFAULT_CHILD_CHUNK_SIZE */
export function parseChildChunkSizeForIngest(input: string): number {
  const t = input.trim();
  if (t === "") return DEFAULT_CHILD_CHUNK_SIZE;
  const n = Number(t);
  if (!Number.isFinite(n)) return DEFAULT_CHILD_CHUNK_SIZE;
  return Math.min(10_000, Math.max(100, Math.floor(n)));
}

export function parseChildChunkOverlapForIngest(
  input: string,
  childChunkSize: number,
): number {
  const t = input.trim();
  const cap = Math.max(0, childChunkSize - 1);
  if (t === "") {
    return Math.min(DEFAULT_CHILD_CHUNK_OVERLAP, cap);
  }
  const n = Number(t);
  if (!Number.isFinite(n)) {
    return Math.min(DEFAULT_CHILD_CHUNK_OVERLAP, cap);
  }
  return Math.min(cap, Math.max(0, Math.floor(n)));
}

export function parseTopK(input: string): number {
  const t = input.trim();
  if (t === "") return DEFAULT_TOP_K;
  const n = Number(t);
  if (!Number.isFinite(n)) return DEFAULT_TOP_K;
  return Math.min(50, Math.max(1, Math.floor(n)));
}

/** Matches backend RagPipelineOptions defaults (all off = native vector search) */
export const DEFAULT_RAG_OPTIONS: RagPipelineOptions = {
  top_k: 4,
  query_rewrite: false,
  multi_kb: false,
  hybrid: false,
  multi_route: false,
  rerank: false,
  parent_child: false,
  hybrid_vector_weight: 0.5,
};

/** Chat RAG top_k 1–100, per backend schema max */
export function parseChatRagTopK(input: string): number {
  const t = input.trim();
  if (t === "") return DEFAULT_RAG_OPTIONS.top_k;
  const n = Number(t);
  if (!Number.isFinite(n)) return DEFAULT_RAG_OPTIONS.top_k;
  return Math.min(100, Math.max(1, Math.floor(n)));
}

/** Pre-rerank candidates：blank → backend default max(top_k*4, 16); else 1–200 */
export function parseChatRerankTopN(input: string): number | null {
  const t = input.trim();
  if (t === "") return null;
  const n = Number(t);
  if (!Number.isFinite(n)) return null;
  return Math.min(200, Math.max(1, Math.floor(n)));
}
