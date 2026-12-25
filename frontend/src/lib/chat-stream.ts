/**
 * @fileoverview Chat SSE and history message parsing
 * @description Aligns with SSE lines from POST /api/chat/{id}/messages and RAG context encoding in assistant messages
 */

import type { Citation } from "@/lib/api";
import { citationsFromRagContextBase64 } from "@/lib/rag-context";

/**
 * History content split: Base64(context JSON) + "__LLM_RESPONSE__" + LLM body
 */
export function parseCitationsFromContent(content: string): {
  text: string;
  citations: Citation[];
} {
  if (!content.includes("__LLM_RESPONSE__")) {
    return { text: content, citations: [] };
  }
  const parts = content.split("__LLM_RESPONSE__");
  const contextBase64 = parts[0];
  const llmResponse = parts.slice(1).join("__LLM_RESPONSE__");
  const citations = citationsFromRagContextBase64(contextBase64);
  return { text: llmResponse, citations };
}

/** Parse data payload from SSE lines (tolerates \\r and optional space after data:) */
export function sseDataPayload(line: string): string | null {
  const t = line.replace(/\r$/, "").trimEnd();
  if (!t.toLowerCase().startsWith("data:")) return null;
  return t.slice(5).trimStart();
}
