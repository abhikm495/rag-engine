/**
 * @fileoverview Shared utilities
 * @description Helpers reused across modules
 */

import type { DocumentItem, ProcessingTask } from "./api";

/**
 * processing task to display (latest by id; ORM order may vary)
 */
export function getLatestProcessingTask(doc: DocumentItem): ProcessingTask | null {
  const tasks = doc.processing_tasks;
  if (!tasks?.length) return null;
  return [...tasks].sort((a, b) => a.id - b.id).at(-1) ?? null;
}

/**
 * UI status: use latest task if any; when no task (legacy or deleted)
 * ingested documents treated as"Completed"，so the list still shows a status badge.
 */
export function getDisplayProcessingTask(doc: DocumentItem): ProcessingTask | null {
  const last = getLatestProcessingTask(doc);
  if (last) return last;
  return {
    id: -1,
    status: "completed",
    error_message: null,
    document_id: doc.id,
    knowledge_base_id: doc.knowledge_base_id,
    created_at: doc.updated_at,
    updated_at: doc.updated_at,
  };
}

/**
 * Whether the document is still queued (full detail page not available yet)
 */
export function isDocumentProcessing(doc: DocumentItem): boolean {
  const last = getLatestProcessingTask(doc);
  if (!last) return false;
  return last.status === "pending" || last.status === "processing";
}

/**
 * Format file size
 * @param bytes - file size in bytes
 * @returns human-readable string, e.g. "1.5 KB"
 */
export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return bytes + " B";
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
  return (bytes / (1024 * 1024)).toFixed(1) + " MB";
}
