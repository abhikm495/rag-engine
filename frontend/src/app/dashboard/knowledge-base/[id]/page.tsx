/**
 * @fileoverview Knowledge base detail page
 * @description Knowledge base detail: upload, preview, processing, retrieval test
 */

"use client";
import { useEffect, useState, useCallback, useMemo } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import {
  knowledgeBaseApi,
  ApiError,
  KnowledgeBase,
  DocumentItem,
  RetrievalResult,
} from "@/lib/api";
import { useDocumentPipeline } from "@/hooks/useDocumentPipeline";
import { PATH } from "@/lib/routes";
import {
  ArrowLeftIcon,
  EditIcon,
  UploadIcon,
  FileIcon,
  ChevronRightIcon,
  TrashIcon,
} from "@/components/icons";
import { Toast } from "@/components/Toast";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import {
  formatFileSize,
  getDisplayProcessingTask,
  isDocumentProcessing,
} from "@/lib/utils";
import {
  DEFAULT_CHILD_CHUNK_OVERLAP,
  DEFAULT_CHILD_CHUNK_SIZE,
  DEFAULT_CHUNK_OVERLAP,
  DEFAULT_CHUNK_SIZE,
  DEFAULT_PARENT_CHUNK_OVERLAP,
  DEFAULT_PARENT_CHUNK_SIZE,
  DEFAULT_TOP_K,
  parseTopK,
} from "@/lib/form-defaults";

const STATUS_MAP: Record<string, { label: string; color: string }> = {
  pending: {
    label: "Queued",
    color: "border border-amber-200/90 bg-amber-50 text-amber-950",
  },
  processing: {
    label: "Processing",
    color: "border border-sky-200/90 bg-sky-50 text-sky-950",
  },
  completed: {
    label: "Completed",
    color: "border border-emerald-200/90 bg-emerald-50 text-emerald-950",
  },
  failed: { label: "Failed", color: "border border-rose-200/90 bg-rose-50 text-rose-950" },
  exists: {
    label: "Identical content",
    color: "border border-border bg-surface-muted text-muted",
  },
  pending_replace: {
    label: "Pending overwrite",
    color: "border border-amber-200/90 bg-amber-50 text-amber-950",
  },
};

function StatusBadge({ status }: { status: string }) {
  const s = STATUS_MAP[status] ?? {
    label: status,
    color: "border border-border bg-surface-muted text-muted",
  };
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${s.color}`}>
      {s.label}
    </span>
  );
}

export default function KnowledgeBaseDetailPage() {
  const params = useParams();
  const id = params.id as string;

  const [kb, setKb] = useState<KnowledgeBase | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [toast, setToast] = useState({ msg: "", type: "success" as "success" | "error" | "info", show: false });

  const [cleaning, setCleaning] = useState(false);
  const [deletingDoc, setDeletingDoc] = useState<number | null>(null);
  const [confirmDeleteDoc, setConfirmDeleteDoc] = useState<DocumentItem | null>(null);
  const [selectedDocIds, setSelectedDocIds] = useState<number[]>([]);
  const [confirmBatchDelete, setConfirmBatchDelete] = useState(false);
  const [batchDeleting, setBatchDeleting] = useState(false);

  const [query, setQuery] = useState("");
  /** result count; blank uses default */
  const [topKInput, setTopKInput] = useState("");
  const [retrieving, setRetrieving] = useState(false);
  const [retrievalResults, setRetrievalResults] = useState<RetrievalResult[]>([]);
  const [retrievalError, setRetrievalError] = useState("");

  const showToast = useCallback((msg: string, type: "success" | "error" | "info" = "error") => {
    setToast({ msg, type, show: true });
  }, []);

  const handleDeleteDocument = useCallback(async () => {
    if (!confirmDeleteDoc || !kb) return;
    const doc = confirmDeleteDoc;
    setDeletingDoc(doc.id);
    try {
      await knowledgeBaseApi.deleteDocument(kb.id, doc.id);
      setKb((prev) =>
        prev
          ? { ...prev, documents: prev.documents.filter((d) => d.id !== doc.id) }
          : null,
      );
      showToast("Document deleted", "success");
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : "Delete failed", "error");
    } finally {
      setDeletingDoc(null);
      setConfirmDeleteDoc(null);
    }
  }, [confirmDeleteDoc, kb, showToast]);

  useEffect(() => {
    if (!kb) return;
    const valid = new Set(kb.documents.map((d) => d.id));
    setSelectedDocIds((prev) => prev.filter((id) => valid.has(id)));
  }, [kb]);

  const handleBatchDeleteDocuments = useCallback(async () => {
    if (!kb || selectedDocIds.length === 0) return;
    setBatchDeleting(true);
    try {
      const res = await knowledgeBaseApi.batchDeleteDocuments(kb.id, selectedDocIds);
      const removed = new Set(res.deleted);
      setKb((prev) =>
        prev
          ? {
              ...prev,
              documents: prev.documents.filter((d) => !removed.has(d.id)),
            }
          : null,
      );
      setSelectedDocIds([]);
      setConfirmBatchDelete(false);
      if (res.failed.length > 0) {
        showToast(
          `Deleted ${res.deleted.length}; ${res.failed.length} not deleted or failed`,
          "info",
        );
      } else {
        showToast(`Deleted ${res.deleted.length} document(s)`, "success");
      }
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : "Batch delete failed", "error");
    } finally {
      setBatchDeleting(false);
    }
  }, [kb, selectedDocIds, showToast]);

  const fetchKb = useCallback(async () => {
    try {
      setError("");
      const data = await knowledgeBaseApi.get(Number(id));
      setKb(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load details");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    fetchKb();
  }, [fetchKb]);

  const pendingUploadTaskIds = useMemo(
    () => kb?.pending_upload_tasks?.map((t) => t.task_id) ?? [],
    [kb?.pending_upload_tasks],
  );

  const {
    uploading,
    uploadResults,
    dragOver,
    setDragOver,
    fileInputRef,
    processing,
    pollingTaskIds,
    chunkSizeInput,
    setChunkSizeInput,
    chunkOverlapInput,
    setChunkOverlapInput,
    parentChunkSizeInput,
    setParentChunkSizeInput,
    parentChunkOverlapInput,
    setParentChunkOverlapInput,
    childChunkSizeInput,
    setChildChunkSizeInput,
    childChunkOverlapInput,
    setChildChunkOverlapInput,
    previewing,
    previewData,
    previewError,
    showPreview,
    setShowPreview,
    expandedChunks,
    onFileChange,
    onDrop,
    handlePreview,
    handleProcess,
    toggleChunkExpand,
  } = useDocumentPipeline(Number(id), {
    fetchKb,
    showToast,
    pendingUploadTaskIds,
    parentChildChunking: kb?.parent_child_chunking ?? false,
  });

  const handleCleanup = async () => {
    setCleaning(true);
    try {
      const data = await knowledgeBaseApi.cleanup();
      showToast(data.message || "Cleanup complete", "success");
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : "Cleanup failed", "error");
    } finally {
      setCleaning(false);
    }
  };

  const handleRetrieval = async () => {
    if (!query.trim()) return;
    setRetrieving(true);
    setRetrievalError("");
    setRetrievalResults([]);
    try {
      const data = await knowledgeBaseApi.testRetrieval({
        query: query.trim(),
        kb_id: Number(id),
        top_k: parseTopK(topKInput),
      });
      setRetrievalResults(data.results);
    } catch (err) {
      setRetrievalError(err instanceof ApiError ? err.message : "Search failed");
    } finally {
      setRetrieving(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="animate-pulse text-muted">Loading...</div>
      </div>
    );
  }

  if (error || !kb) {
    return (
      <div className="max-w-3xl mx-auto">
        <Link
          href={PATH.knowledgeBase}
          className="text-sm text-muted hover:text-ink transition-colors inline-flex items-center gap-1 mb-4"
        >
          <ArrowLeftIcon className="w-4 h-4" />
          Back to list
        </Link>
        <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg text-sm">
          {error || "Knowledge base not found"}
        </div>
      </div>
    );
  }

  const pendingUploads = uploadResults.filter((r) => !r.skip_processing);
  const isPolling =
    pollingTaskIds.length > 0 || (kb.pending_upload_tasks?.length ?? 0) > 0;

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <Link
        href={PATH.knowledgeBase}
        className="text-sm text-muted hover:text-ink transition-colors inline-flex items-center gap-1"
      >
        <ArrowLeftIcon className="w-4 h-4" />
        Back to list
      </Link>

      <div className="bg-surface rounded-xl border border-border p-6">
        <div className="flex items-start justify-between mb-4 gap-4">
          <div className="min-w-0">
            <h1 className="text-2xl font-bold text-ink truncate">{kb.name}</h1>
            <p className="text-sm text-muted mt-1">
              {kb.description || "No description"}
            </p>
            {kb.parent_child_chunking ? (
              <p className="mt-2 text-xs text-amber-800 bg-amber-50 border border-amber-100 rounded-md px-2 py-1 inline-block">
                Parent-child chunking on (children embedded; enable expansion in chat)
              </p>
            ) : null}
          </div>
          <Link
            href={PATH.knowledgeBaseEdit(kb.id)}
            className="inline-flex items-center gap-1.5 text-sm text-accent hover:text-accent-hover border border-accent/30 hover:bg-accent-muted px-3 py-1.5 rounded-lg transition-colors flex-shrink-0"
          >
            <EditIcon className="w-4 h-4" />
            Edit
          </Link>
        </div>
        <div className="grid grid-cols-3 gap-4 text-sm border-t border-border pt-4">
          <div>
            <span className="text-muted">Documents</span>
            <p className="text-ink mt-0.5 font-medium">{kb.documents.length}</p>
          </div>
          <div>
            <span className="text-muted">Created</span>
            <p className="text-ink mt-0.5">
              {new Date(kb.created_at).toLocaleString("zh-CN")}
            </p>
          </div>
          <div>
            <span className="text-muted">Updated</span>
            <p className="text-ink mt-0.5">
              {new Date(kb.updated_at).toLocaleString("zh-CN")}
            </p>
          </div>
        </div>
      </div>

      <div className="bg-surface rounded-xl border border-border p-6">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-ink">Upload documents</h2>
          <button
            onClick={handleCleanup}
            disabled={cleaning}
            className="inline-flex items-center gap-1.5 text-xs text-muted hover:text-ink border border-border hover:bg-surface-muted px-2.5 py-1.5 rounded-lg transition-colors disabled:opacity-50"
            title="Clean up stale temporary uploads (older than 24 hours)"
          >
            <TrashIcon className="w-3.5 h-3.5" />
            {cleaning ? "Cleaning up..." : "Clean up temp files"}
          </button>
        </div>

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={onDrop}
          onClick={() => fileInputRef.current?.click()}
          className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-colors ${
            dragOver
              ? "border-accent bg-accent-muted"
              : "border-border hover:border-ink/25 hover:bg-surface-muted"
          }`}
        >
          <UploadIcon className="w-10 h-10 text-muted mx-auto mb-3" />
          {uploading ? (
            <p className="text-sm text-accent font-medium">Uploading...</p>
          ) : (
            <>
              <p className="text-sm text-muted font-medium">
                Drag files here or click to browse
              </p>
              <p className="text-xs text-muted mt-1">
                Supports PDF, TXT, Markdown, DOCX, and more
              </p>
              <p className="text-xs text-muted mt-3 max-w-lg mx-auto leading-relaxed">
                Deduplication: uploads are skipped only when an existing document has the {" "}
                <span className="text-ink font-medium">same filename and identical content</span>
                . Same name with different content overwrites the document and updates vectors incrementally.
              </p>
            </>
          )}
          <input
            ref={fileInputRef}
            type="file"
            multiple
            className="hidden"
            onChange={onFileChange}
            accept=".pdf,.txt,.md,.docx,.doc,.csv,.json"
          />
        </div>

        {uploadResults.length > 0 && (
          <div className="mt-4 space-y-2">
            <h3 className="text-sm font-medium text-ink">Upload results</h3>
            {uploadResults.map((r, i) => (
              <div
                key={r.upload_id ?? r.document_id ?? `upload-${i}`}
                className="flex items-start justify-between gap-3 px-3 py-2.5 bg-surface-muted rounded-lg text-sm"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <FileIcon className="w-4 h-4 text-muted flex-shrink-0 mt-0.5" />
                    <span className="text-ink font-medium truncate">{r.file_name}</span>
                  </div>
                  {r.status === "exists" && (
                    <p className="text-xs text-muted mt-1 pl-6 leading-relaxed">
                      Filename and content match an existing document; upload and processing skipped.
                    </p>
                  )}
                  {r.status === "pending_replace" && (
                    <p className="text-xs text-amber-900/80 mt-1 pl-6 leading-relaxed">
                      Same filename but content changed; Process will overwrite and update vectors.
                    </p>
                  )}
                  {r.status === "pending" && (
                    <p className="text-xs text-muted mt-1 pl-6 leading-relaxed">
                      New file; will be ingested after processing.
                    </p>
                  )}
                </div>
                <div className="flex-shrink-0 pt-0.5">
                  <StatusBadge status={r.status} />
                </div>
              </div>
            ))}

            {pendingUploads.length > 0 && (
              <>
                <div className="mt-3 p-3 bg-surface-muted rounded-xl space-y-3">
                  <div>
                    <h4 className="text-xs font-medium text-muted tracking-wide">
                      Chunking (preview matches ingest)
                    </h4>
                    <p className="text-[11px] text-muted mt-1 leading-relaxed">
                      {kb.parent_child_chunking ? (
                        <>
                          This knowledge base uses{" "}
                          <span className="font-medium text-ink">parent-child chunking</span>
                          : set parent and child size/overlap; blank uses defaults (parent {" "}
                          {DEFAULT_PARENT_CHUNK_SIZE}/{DEFAULT_PARENT_CHUNK_OVERLAP}, child {" "}
                          {DEFAULT_CHILD_CHUNK_SIZE}/{DEFAULT_CHILD_CHUNK_OVERLAP}). Top two fields are baseline sizes for API validation; defaults are fine.
                        </>
                      ) : (
                        <>
                          Defaults: chunk size {DEFAULT_CHUNK_SIZE} chars, overlap{" "}
                          {DEFAULT_CHUNK_OVERLAP} chars (same as ingest defaults).
                        </>
                      )}
                    </p>
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="block text-xs text-muted mb-1">
                        {kb.parent_child_chunking
                          ? "Baseline: max chars per chunk"
                          : "Max chars per chunk"}
                      </label>
                      <input
                        type="text"
                        inputMode="numeric"
                        value={chunkSizeInput}
                        onChange={(e) =>
                          setChunkSizeInput(e.target.value.replace(/\D/g, ""))
                        }
                        placeholder={`Default ${DEFAULT_CHUNK_SIZE}`}
                        className="w-full border border-border rounded-lg px-2.5 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-accent/30 focus:border-accent"
                      />
                    </div>
                    <div>
                      <label className="block text-xs text-muted mb-1">
                        {kb.parent_child_chunking
                          ? "Baseline: overlap between chunks"
                          : "Overlap between chunks"}
                      </label>
                      <input
                        type="text"
                        inputMode="numeric"
                        value={chunkOverlapInput}
                        onChange={(e) =>
                          setChunkOverlapInput(e.target.value.replace(/\D/g, ""))
                        }
                        placeholder={`Default ${DEFAULT_CHUNK_OVERLAP}`}
                        className="w-full border border-border rounded-lg px-2.5 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-accent/30 focus:border-accent"
                      />
                    </div>
                  </div>
                  {kb.parent_child_chunking && (
                    <>
                      <p className="text-[11px] text-muted font-medium text-ink">
                        Parent chunks (stored in DB, not embedded)
                      </p>
                      <div className="grid grid-cols-2 gap-3">
                        <div>
                          <label className="block text-xs text-muted mb-1">
                            Parent max chars
                          </label>
                          <input
                            type="text"
                            inputMode="numeric"
                            value={parentChunkSizeInput}
                            onChange={(e) =>
                              setParentChunkSizeInput(
                                e.target.value.replace(/\D/g, ""),
                              )
                            }
                            placeholder={`Default ${DEFAULT_PARENT_CHUNK_SIZE}`}
                            className="w-full border border-border rounded-lg px-2.5 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-accent/30 focus:border-accent"
                          />
                        </div>
                        <div>
                          <label className="block text-xs text-muted mb-1">
                            Parent overlap chars
                          </label>
                          <input
                            type="text"
                            inputMode="numeric"
                            value={parentChunkOverlapInput}
                            onChange={(e) =>
                              setParentChunkOverlapInput(
                                e.target.value.replace(/\D/g, ""),
                              )
                            }
                            placeholder={`Default ${DEFAULT_PARENT_CHUNK_OVERLAP}`}
                            className="w-full border border-border rounded-lg px-2.5 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-accent/30 focus:border-accent"
                          />
                        </div>
                      </div>
                      <p className="text-[11px] text-muted font-medium text-ink pt-1">
                        Child chunks (vector store)
                      </p>
                      <div className="grid grid-cols-2 gap-3">
                        <div>
                          <label className="block text-xs text-muted mb-1">
                            Child max chars
                          </label>
                          <input
                            type="text"
                            inputMode="numeric"
                            value={childChunkSizeInput}
                            onChange={(e) =>
                              setChildChunkSizeInput(
                                e.target.value.replace(/\D/g, ""),
                              )
                            }
                            placeholder={`Default ${DEFAULT_CHILD_CHUNK_SIZE}`}
                            className="w-full border border-border rounded-lg px-2.5 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-accent/30 focus:border-accent"
                          />
                        </div>
                        <div>
                          <label className="block text-xs text-muted mb-1">
                            Child overlap chars
                          </label>
                          <input
                            type="text"
                            inputMode="numeric"
                            value={childChunkOverlapInput}
                            onChange={(e) =>
                              setChildChunkOverlapInput(
                                e.target.value.replace(/\D/g, ""),
                              )
                            }
                            placeholder={`Default ${DEFAULT_CHILD_CHUNK_OVERLAP}`}
                            className="w-full border border-border rounded-lg px-2.5 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-accent/30 focus:border-accent"
                          />
                        </div>
                      </div>
                    </>
                  )}
                </div>

                <div className="mt-2 flex gap-2">
                  <button
                    onClick={handlePreview}
                    disabled={previewing || isPolling}
                    className="flex-1 bg-surface text-accent border border-accent/40 py-2.5 rounded-lg text-sm font-medium hover:bg-accent-muted transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    {previewing ? "Previewing..." : "Preview chunks"}
                  </button>
                  <button
                    onClick={handleProcess}
                    disabled={processing || isPolling}
                    className="flex-1 bg-accent text-surface py-2.5 rounded-lg text-sm font-medium hover:bg-accent-hover transition-colors disabled:cursor-not-allowed disabled:bg-border"
                  >
                    {processing
                      ? "Submitting for processing..."
                      : `Process ${pendingUploads.length} document(s)`}
                  </button>
                </div>

                {previewError && (
                  <div className="mt-2 bg-red-50 border border-red-200 text-red-700 px-3 py-2 rounded-lg text-sm">
                    {previewError}
                  </div>
                )}

                {showPreview && Object.keys(previewData).length > 0 && (
                  <div className="mt-3 space-y-3">
                    <div className="flex items-center justify-between">
                      <h4 className="text-sm font-medium text-ink">Chunk preview</h4>
                      <button
                        onClick={() => setShowPreview(false)}
                        className="text-xs text-muted hover:text-muted"
                      >
                        Collapse
                      </button>
                    </div>
                    {Object.entries(previewData).map(([docId, preview]) => {
                      const uploadResult = uploadResults.find(
                        (r) =>
                          r.upload_id === Number(docId) ||
                          r.document_id === Number(docId),
                      );
                      const fileName =
                        uploadResult?.file_name || `Document #${docId}`;
                      return (
                        <div
                          key={docId}
                          className="border border-border rounded-xl overflow-hidden"
                        >
                          <div className="px-3 py-2 bg-surface-muted flex items-center justify-between">
                            <span className="text-sm font-medium text-ink">
                              {fileName}
                            </span>
                            <span className="text-xs text-muted text-right max-w-[min(100%,20rem)]">
                              {kb.parent_child_chunking
                                ? `${preview.total_chunks} chunks total (parent ${preview.parent_chunk_count ?? 0} + child ${preview.child_chunk_count ?? 0})`
                                : `${preview.total_chunks} chunks total`}
                            </span>
                          </div>
                          {kb.parent_child_chunking && (
                            <p className="px-3 py-1.5 text-xs text-muted bg-surface-muted/80 border-b border-border">
                              List shows child chunk previews; parents go to document_chunks but not the vector store.
                            </p>
                          )}
                          <div className="max-h-96 overflow-y-auto divide-y divide-border scrollbar-thin">
                            {preview.chunks.map((chunk, idx) => {
                              const chunkKey = `${docId}-${idx}`;
                              const isExpanded = expandedChunks.has(chunkKey);
                              return (
                                <div
                                  key={chunkKey}
                                  className="px-3 py-2 cursor-pointer hover:bg-surface-muted transition-colors"
                                  onClick={() => toggleChunkExpand(chunkKey)}
                                >
                                  <div className="flex items-center justify-between mb-1">
                                    <span className="text-xs font-mono text-muted">
                                      #{idx + 1}
                                    </span>
                                    <div className="flex items-center gap-2">
                                      <span className="text-xs text-muted">
                                        {chunk.content.length} chars
                                      </span>
                                      <span className="text-xs text-accent">
                                        {isExpanded ? "Collapse" : "Expand"}
                                      </span>
                                    </div>
                                  </div>
                                  <p
                                    className={`text-xs text-muted whitespace-pre-wrap ${
                                      isExpanded ? "" : "line-clamp-3"
                                    }`}
                                  >
                                    {chunk.content}
                                  </p>
                                </div>
                              );
                            })}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </>
            )}
          </div>
        )}

        {isPolling && (
          <div className="mt-4 flex items-center gap-2 rounded-lg border border-accent/30 bg-accent-muted/80 px-3 py-2.5 text-sm text-accent">
            <div
              className="h-4 w-4 flex-shrink-0 animate-spin rounded-full border-2 border-accent border-t-transparent"
              aria-hidden
            />
            <span>
              Documents are processing; see Document list below for status and errors.
            </span>
          </div>
        )}
      </div>

      <div className="bg-surface rounded-xl border border-border p-6">
        <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3 mb-4">
          <h2 className="text-lg font-semibold text-ink">
            Documents
            <span className="text-sm font-normal text-muted ml-2">
              ({kb.documents.length} documents)
            </span>
          </h2>
          {kb.documents.length > 0 && (
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() =>
                  setSelectedDocIds(kb.documents.map((d) => d.id))
                }
                className="text-xs text-muted hover:text-ink px-2 py-1 rounded border border-border hover:bg-surface-muted"
              >
                Select all
              </button>
              <button
                type="button"
                onClick={() => setSelectedDocIds([])}
                disabled={selectedDocIds.length === 0}
                className="text-xs text-muted hover:text-ink px-2 py-1 rounded border border-border hover:bg-surface-muted disabled:opacity-40"
              >
                Clear selection
              </button>
              <button
                type="button"
                onClick={() => setConfirmBatchDelete(true)}
                disabled={selectedDocIds.length === 0}
                className="text-xs text-red-600 hover:text-red-700 px-2 py-1 rounded border border-red-200 hover:bg-red-50 disabled:opacity-40 disabled:cursor-not-allowed"
              >
                Batch delete ({selectedDocIds.length})
              </button>
            </div>
          )}
        </div>

        {kb.documents.length === 0 &&
        !(kb.pending_upload_tasks && kb.pending_upload_tasks.length > 0) ? (
          <div className="text-center py-8 text-muted text-sm">
            No documents yet. Upload files first.
          </div>
        ) : (
          <div className="divide-y divide-border">
            {(kb.pending_upload_tasks ?? []).map((t) => (
              <div
                key={`pending-${t.task_id}`}
                className="py-3 flex items-center justify-between gap-4 -mx-2 px-2 rounded-lg bg-amber-50/50 border border-amber-100/80"
              >
                <div className="flex-1 flex items-center gap-3 min-w-0">
                  <FileIcon className="w-5 h-5 text-muted flex-shrink-0" />
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-ink truncate">
                      {t.file_name}
                    </p>
                    <p className="text-xs text-amber-700/90">
                      Ingesting and embedding…
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2 flex-shrink-0">
                  <StatusBadge status={t.status} />
                  <span className="w-4 h-4 border-2 border-amber-500 border-t-transparent rounded-full animate-spin" />
                </div>
              </div>
            ))}
            {kb.documents.map((doc: DocumentItem) => {
              const displayTask = getDisplayProcessingTask(doc);
              const busy = isDocumentProcessing(doc);
              const rowMain = (
                <>
                  <FileIcon className="w-5 h-5 text-muted flex-shrink-0" />
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-ink truncate">
                      {doc.file_name}
                    </p>
                    <p className="text-xs text-muted">
                      {formatFileSize(doc.file_size)} &middot;{" "}
                      {new Date(doc.created_at).toLocaleString("zh-CN")}
                    </p>
                  </div>
                </>
              );
              return (
                <div
                  key={doc.id}
                  className={`py-3 flex items-center justify-between gap-4 -mx-2 px-2 rounded-lg transition-colors ${
                    busy
                      ? "bg-amber-50/50 border border-amber-100/80"
                      : "hover:bg-surface-muted group"
                  }`}
                >
                  <input
                    type="checkbox"
                    className="rounded border-border text-accent focus:ring-accent flex-shrink-0"
                    checked={selectedDocIds.includes(doc.id)}
                    onChange={() =>
                      setSelectedDocIds((prev) =>
                        prev.includes(doc.id)
                          ? prev.filter((x) => x !== doc.id)
                          : [...prev, doc.id],
                      )
                    }
                    aria-label={`Select ${doc.file_name}`}
                  />
                  {busy ? (
                    <div
                      className="flex-1 flex items-center gap-3 min-w-0 cursor-not-allowed"
                      title="View details after processing completes"
                    >
                      {rowMain}
                    </div>
                  ) : (
                    <Link
                      href={PATH.documentDetail(kb.id, doc.id)}
                      className="flex-1 flex items-center gap-3 min-w-0"
                    >
                      {rowMain}
                    </Link>
                  )}
                  <div className="flex items-center gap-2 flex-shrink-0">
                    {displayTask && <StatusBadge status={displayTask.status} />}
                    <span className="text-xs px-2 py-0.5 bg-surface-muted text-muted rounded hidden sm:inline-block">
                      {doc.content_type}
                    </span>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.preventDefault();
                        setConfirmDeleteDoc(doc);
                      }}
                      disabled={deletingDoc === doc.id}
                      className="p-1.5 text-muted hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors disabled:opacity-50"
                      title="Delete document"
                    >
                      <TrashIcon className="w-4 h-4" />
                    </button>
                    {busy ? (
                      <span
                        className="p-1 text-amber-500/80"
                        title="Processing"
                        aria-hidden
                      >
                        <ChevronRightIcon className="w-4 h-4 opacity-40" />
                      </span>
                    ) : (
                      <Link
                        href={PATH.documentDetail(kb.id, doc.id)}
                        className="p-1 text-muted hover:text-muted"
                      >
                        <ChevronRightIcon className="w-4 h-4" />
                      </Link>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {kb.documents.length > 0 && (
        <div className="bg-surface rounded-xl border border-border p-6">
          <h2 className="text-lg font-semibold text-ink mb-4">
            Retrieval test
          </h2>
          <div className="flex flex-col sm:flex-row gap-3">
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleRetrieval()}
              placeholder="Question or keywords for vector search…"
              className="flex-1 border border-border rounded-lg px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-accent/30 focus:border-accent"
            />
            <div className="flex flex-col gap-1">
              <label className="text-[11px] text-muted whitespace-nowrap">
                Top results
              </label>
              <div className="flex gap-2">
              <input
                type="text"
                inputMode="numeric"
                value={topKInput}
                onChange={(e) =>
                  setTopKInput(e.target.value.replace(/\D/g, ""))
                }
                placeholder={`Default ${DEFAULT_TOP_K}`}
                title={`Blank uses ${DEFAULT_TOP_K} results`}
                className="w-[5.5rem] border border-border rounded-lg px-2 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-accent/30 focus:border-accent"
              />
              <button
                onClick={handleRetrieval}
                disabled={retrieving || !query.trim()}
                className="bg-accent text-surface px-5 py-2.5 rounded-lg text-sm font-medium hover:bg-accent-hover transition-colors disabled:cursor-not-allowed disabled:bg-border flex-shrink-0"
              >
                {retrieving ? "Searching..." : "Search"}
              </button>
              </div>
            </div>
          </div>
          <p className="text-[11px] text-muted mt-2">
            Leave blank for top {DEFAULT_TOP_K} most relevant chunks (same default as chat/eval; 1–50).
          </p>

          {retrievalError && (
            <div className="mt-3 bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg text-sm">
              {retrievalError}
            </div>
          )}

          {retrievalResults.length > 0 && (
            <div className="mt-4 space-y-3">
              {retrievalResults.map((r, i) => (
                <div
                  key={`retrieval-${i}-${r.score}`}
                  className="border border-border rounded-xl p-4"
                >
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-xs font-medium text-muted">
                      #{i + 1}
                    </span>
                    <span className="text-xs text-accent font-mono">
                      score: {r.score.toFixed(4)}
                    </span>
                  </div>
                  <p className="text-sm text-ink whitespace-pre-wrap leading-relaxed">
                    {r.content}
                  </p>
                  {r.metadata && Object.keys(r.metadata).length > 0 && (
                    <div className="mt-2 pt-2 border-t border-border">
                      <div className="flex flex-wrap gap-2">
                        {Object.entries(r.metadata).map(([k, v]) => (
                          <span
                            key={k}
                            className="text-xs bg-surface-muted text-muted px-2 py-0.5 rounded"
                          >
                            {k}: {String(v)}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      <ConfirmDialog
        open={!!confirmDeleteDoc}
        title="Delete document"
        description={`Are you sure you want to delete the document "${confirmDeleteDoc?.file_name}"? This cannot be undone; vectors and the file will be removed.`}
        confirmText="Delete"
        variant="danger"
        loading={deletingDoc !== null}
        onConfirm={handleDeleteDocument}
        onCancel={() => setConfirmDeleteDoc(null)}
      />

      <ConfirmDialog
        open={confirmBatchDelete}
        title="Batch delete documents"
        description={`Delete ${selectedDocIds.length} selected documents? This cannot be undone; vectors and files will be removed.`}
        confirmText="Delete"
        variant="danger"
        loading={batchDeleting}
        onConfirm={handleBatchDeleteDocuments}
        onCancel={() => setConfirmBatchDelete(false)}
      />

      <Toast
        message={toast.msg}
        type={toast.type}
        visible={toast.show}
        onClose={() => setToast((p) => ({ ...p, show: false }))}
      />
    </div>
  );
}
