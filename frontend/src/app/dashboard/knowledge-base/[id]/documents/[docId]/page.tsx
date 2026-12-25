/**
 * @fileoverview Document detail page
 * @description Single document details and processing tasks
 */

"use client";
import { useEffect, useState, useCallback, useRef } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import {
  knowledgeBaseApi,
  DocumentItem,
  ApiError,
  type ReplaceDocumentChunkParams,
} from "@/lib/api";
import {
  DEFAULT_CHUNK_OVERLAP,
  DEFAULT_CHUNK_SIZE,
  DEFAULT_PARENT_CHUNK_OVERLAP,
  DEFAULT_PARENT_CHUNK_SIZE,
  DEFAULT_CHILD_CHUNK_OVERLAP,
  DEFAULT_CHILD_CHUNK_SIZE,
  parseChildChunkOverlapForIngest,
  parseChildChunkSizeForIngest,
  parseParentChunkOverlapForIngest,
  parseParentChunkSizeForIngest,
  parseReplaceChunkOverlap,
  parseReplaceChunkSize,
} from "@/lib/form-defaults";
import { PATH } from "@/lib/routes";
import {
  formatFileSize,
  getDisplayProcessingTask,
  getLatestProcessingTask,
  isDocumentProcessing,
} from "@/lib/utils";
import { ArrowLeftIcon, FileIcon, TrashIcon } from "@/components/icons";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { Toast } from "@/components/Toast";

/** Status map */
const STATUS_MAP: Record<string, { label: string; color: string }> = {
  pending: { label: "Queued", color: "text-amber-800 bg-amber-50" },
  processing: { label: "Processing", color: "text-accent bg-accent-muted" },
  completed: { label: "Completed", color: "text-accent bg-accent-muted" },
  failed: { label: "Failed", color: "text-red-600 bg-red-50" },
};

/**
 * Status badge
 */
function StatusBadge({ status }: { status: string }) {
  const s = STATUS_MAP[status] ?? {
    label: status,
    color: "text-muted bg-surface-muted",
  };
  return (
    <span
      className={`inline-flex items-center px-2.5 py-1 rounded-md text-xs font-medium ${s.color}`}
    >
      {s.label}
    </span>
  );
}

/**
 * Info row component
 */
function InfoItem({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <span className="text-xs text-muted">{label}</span>
      <p className="text-sm text-ink mt-0.5 font-medium truncate">
        {value}
      </p>
    </div>
  );
}

/**
 * Detail row component
 */
function DetailRow({
  label,
  value,
  mono,
}: {
  label: string;
  value: string;
  mono?: boolean;
}) {
  return (
    <div className="flex items-start gap-4">
      <span className="text-sm text-muted w-36 flex-shrink-0">{label}</span>
      <span
        className={`text-sm text-ink break-all ${mono ? "font-mono text-xs leading-5" : ""}`}
      >
        {value}
      </span>
    </div>
  );
}

// ==================== Main component ====================

export default function DocumentDetailPage() {
  const params = useParams();
  const router = useRouter();
  const kbId = params.id as string;
  const docId = params.docId as string;

  // ==================== State ====================

  const [doc, setDoc] = useState<DocumentItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [deleting, setDeleting] = useState(false);
  const [replacing, setReplacing] = useState(false);
  const replaceInputRef = useRef<HTMLInputElement>(null);
  const [replaceChunkSizeInput, setReplaceChunkSizeInput] = useState("");
  const [replaceChunkOverlapInput, setReplaceChunkOverlapInput] = useState("");
  const [replaceParentChunkSizeInput, setReplaceParentChunkSizeInput] = useState("");
  const [replaceParentChunkOverlapInput, setReplaceParentChunkOverlapInput] =
    useState("");
  const [replaceChildChunkSizeInput, setReplaceChildChunkSizeInput] = useState("");
  const [replaceChildChunkOverlapInput, setReplaceChildChunkOverlapInput] =
    useState("");
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [toast, setToast] = useState({
    msg: "",
    type: "success" as "success" | "error" | "info",
    show: false,
  });

  const showToastMsg = useCallback(
    (msg: string, type: "success" | "error" | "info" = "error") => {
      setToast({ msg, type, show: true });
    },
    [],
  );

  // ==================== Data loading ====================

  const fetchDocument = useCallback(async (opts?: { silent?: boolean }) => {
    const silent = opts?.silent;
    try {
      if (!silent) setError("");
      const data = await knowledgeBaseApi.getDocument(Number(kbId), Number(docId));
      setDoc(data);
    } catch (err) {
      if (!silent) {
        setError(err instanceof ApiError ? err.message : "Failed to load document details");
      }
    } finally {
      if (!silent) setLoading(false);
    }
  }, [kbId, docId]);

  useEffect(() => {
    fetchDocument();
  }, [fetchDocument]);

  /** When opening the detail URL while processing, poll until done or failed */
  useEffect(() => {
    if (!doc || !isDocumentProcessing(doc)) return;
    const t = setInterval(() => {
      fetchDocument({ silent: true });
    }, 3000);
    return () => clearInterval(t);
  }, [doc, fetchDocument]);

  const handleReplaceFileChange = useCallback(
    async (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0];
      e.target.value = "";
      if (!file || !doc) return;

      const incoming = file.name.replace(/^.*[/\\]/, "");
      if (incoming !== doc.file_name) {
        showToastMsg(
          `Filename must match the current document (current: ${doc.file_name}, selected: ${incoming})`,
          "error",
        );
        return;
      }

      const chunkSize = parseReplaceChunkSize(replaceChunkSizeInput);
      const chunkOverlap = parseReplaceChunkOverlap(
        replaceChunkOverlapInput,
        chunkSize,
      );

      setReplacing(true);
      try {
        const chunkParams: ReplaceDocumentChunkParams = {
          chunk_size: chunkSize,
          chunk_overlap: chunkOverlap,
        };
        if (doc.parent_child_chunking) {
          const ps = parseParentChunkSizeForIngest(replaceParentChunkSizeInput);
          const po = parseParentChunkOverlapForIngest(
            replaceParentChunkOverlapInput,
            ps,
          );
          const cs = parseChildChunkSizeForIngest(replaceChildChunkSizeInput);
          const co = parseChildChunkOverlapForIngest(
            replaceChildChunkOverlapInput,
            cs,
          );
          chunkParams.parent_chunk_size = ps;
          chunkParams.parent_chunk_overlap = po;
          chunkParams.child_chunk_size = cs;
          chunkParams.child_chunk_overlap = co;
        }
        await knowledgeBaseApi.replaceDocument(
          Number(kbId),
          Number(docId),
          file,
          chunkParams,
        );
        showToastMsg("Document updated and re-embedded", "success");
        await fetchDocument({ silent: true });
      } catch (err) {
        showToastMsg(
          err instanceof ApiError ? err.message : "Replace failed",
          "error",
        );
      } finally {
        setReplacing(false);
      }
    },
    [
      doc,
      kbId,
      docId,
      fetchDocument,
      showToastMsg,
      replaceChunkSizeInput,
      replaceChunkOverlapInput,
      replaceParentChunkSizeInput,
      replaceParentChunkOverlapInput,
      replaceChildChunkSizeInput,
      replaceChildChunkOverlapInput,
    ],
  );

  const handleDelete = useCallback(async () => {
    setDeleting(true);
    try {
      await knowledgeBaseApi.deleteDocument(Number(kbId), Number(docId));
      showToastMsg("Document deleted", "success");
      setTimeout(() => router.replace(PATH.knowledgeBaseDetail(kbId)), 400);
    } catch (err) {
      showToastMsg(err instanceof ApiError ? err.message : "Delete failed", "error");
      setDeleting(false);
    }
  }, [kbId, docId, router, showToastMsg]);

  // ==================== Render ====================

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="animate-pulse text-muted">Loading...</div>
      </div>
    );
  }

  if (error || !doc) {
    return (
      <div className="max-w-3xl mx-auto">
        <Link
          href={PATH.knowledgeBaseDetail(kbId)}
          className="text-sm text-muted hover:text-ink transition-colors inline-flex items-center gap-1 mb-4"
        >
          <ArrowLeftIcon className="w-4 h-4" />
          Back to knowledge base
        </Link>
        <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg text-sm">
          {error || "Document not found"}
        </div>
      </div>
    );
  }

  const lastTask = getLatestProcessingTask(doc);
  const displayTask = getDisplayProcessingTask(doc);

  if (isDocumentProcessing(doc)) {
    return (
      <div className="max-w-4xl mx-auto space-y-6">
        <Link
          href={PATH.knowledgeBaseDetail(kbId)}
          className="text-sm text-muted hover:text-ink transition-colors inline-flex items-center gap-1"
        >
          <ArrowLeftIcon className="w-4 h-4" />
          Back to knowledge base
        </Link>

        <div className="bg-surface rounded-lg border border-amber-200 p-8 text-center shadow-sm">
          <div className="inline-flex items-center justify-center w-12 h-12 rounded-full bg-amber-50 mb-4">
            <div className="w-6 h-6 border-2 border-amber-500 border-t-transparent rounded-full animate-spin" />
          </div>
          <h1 className="text-lg font-semibold text-ink">Document processing</h1>
          <p className="text-sm text-muted mt-2 truncate max-w-md mx-auto">
            {doc.file_name}
          </p>
          <div className="mt-4 flex justify-center">
            {lastTask ? <StatusBadge status={lastTask.status} /> : null}
          </div>
          <p className="text-sm text-muted mt-4 leading-relaxed">
            Full details appear automatically when processing completes, or return to the knowledge base later.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {/* ========== Back link ========== */}
      <Link
        href={PATH.knowledgeBaseDetail(kbId)}
        className="text-sm text-muted hover:text-ink transition-colors inline-flex items-center gap-1"
      >
        <ArrowLeftIcon className="w-4 h-4" />
        Back to knowledge base
      </Link>

      {/* ========== Document info ========== */}
      <div className="bg-surface rounded-lg border border-border p-6">
        <div className="flex items-start gap-4 mb-6">
          <div className="w-12 h-12 bg-accent-muted rounded-lg flex items-center justify-center flex-shrink-0">
            <FileIcon className="w-6 h-6 text-accent" />
          </div>
          <div className="flex-1 min-w-0">
            <h1 className="text-xl font-bold text-ink truncate">
              {doc.file_name}
            </h1>
            <p className="text-sm text-muted mt-1">
              Document ID: {doc.id}
            </p>
          </div>
          <div className="flex items-center gap-2 flex-shrink-0 flex-wrap justify-end">
            {displayTask && <StatusBadge status={displayTask.status} />}
            <input
              ref={replaceInputRef}
              type="file"
              className="sr-only"
              aria-hidden
              onChange={handleReplaceFileChange}
            />
            <button
              type="button"
              onClick={() => replaceInputRef.current?.click()}
              disabled={replacing || deleting}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm text-accent hover:bg-accent-muted border border-accent/30 rounded-lg transition-colors disabled:opacity-50"
            >
              <FileIcon className="w-4 h-4" />
              {replacing ? "Updating..." : "Replace file"}
            </button>
            <button
              type="button"
              onClick={() => setShowDeleteConfirm(true)}
              disabled={deleting || replacing}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm text-red-600 hover:bg-red-50 border border-red-200 rounded-lg transition-colors disabled:opacity-50"
            >
              <TrashIcon className="w-4 h-4" />
              {deleting ? "Deleting..." : "Delete"}
            </button>
          </div>
        </div>

        <div className="border-t border-border pt-5 mt-5">
          <h3 className="text-sm font-medium text-ink mb-1">
            Chunking for file replace
          </h3>
          <p className="text-xs text-muted mb-3 leading-relaxed">
            Applies when you click Replace file and choose a same-name file. Leave blank for defaults: {" "}
            {DEFAULT_CHUNK_SIZE} chars, overlap {DEFAULT_CHUNK_OVERLAP} chars.
            {doc.parent_child_chunking && (
              <>
                {" "}
                This knowledge base uses parent-child chunking. Set parent and child size/overlap (same as upload page).
              </>
            )}
          </p>
          <div className="grid grid-cols-2 gap-3 max-w-md">
            <div>
              <label className="block text-xs text-muted mb-1">
                {doc.parent_child_chunking
                  ? "Baseline: max chars per chunk"
                  : "Max chars per chunk"}
              </label>
              <input
                type="text"
                inputMode="numeric"
                value={replaceChunkSizeInput}
                onChange={(e) =>
                  setReplaceChunkSizeInput(e.target.value.replace(/\D/g, ""))
                }
                placeholder={`Default ${DEFAULT_CHUNK_SIZE}`}
                disabled={replacing || deleting}
                className="w-full border border-border rounded-lg px-2.5 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-accent/30 focus:border-accent disabled:opacity-50"
              />
            </div>
            <div>
              <label className="block text-xs text-muted mb-1">
                {doc.parent_child_chunking
                  ? "Baseline: overlap between chunks"
                  : "Overlap between chunks"}
              </label>
              <input
                type="text"
                inputMode="numeric"
                value={replaceChunkOverlapInput}
                onChange={(e) =>
                  setReplaceChunkOverlapInput(e.target.value.replace(/\D/g, ""))
                }
                placeholder={`Default ${DEFAULT_CHUNK_OVERLAP}`}
                disabled={replacing || deleting}
                className="w-full border border-border rounded-lg px-2.5 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-accent/30 focus:border-accent disabled:opacity-50"
              />
            </div>
          </div>
          {doc.parent_child_chunking && (
            <div className="mt-4 space-y-3 max-w-md">
              <p className="text-xs font-medium text-ink">Parent chunks (DB only, not embedded)</p>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs text-muted mb-1">
                    Parent max chars
                  </label>
                  <input
                    type="text"
                    inputMode="numeric"
                    value={replaceParentChunkSizeInput}
                    onChange={(e) =>
                      setReplaceParentChunkSizeInput(
                        e.target.value.replace(/\D/g, ""),
                      )
                    }
                    placeholder={`Default ${DEFAULT_PARENT_CHUNK_SIZE}`}
                    disabled={replacing || deleting}
                    className="w-full border border-border rounded-lg px-2.5 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-accent/30 focus:border-accent disabled:opacity-50"
                  />
                </div>
                <div>
                  <label className="block text-xs text-muted mb-1">
                    Parent overlap chars
                  </label>
                  <input
                    type="text"
                    inputMode="numeric"
                    value={replaceParentChunkOverlapInput}
                    onChange={(e) =>
                      setReplaceParentChunkOverlapInput(
                        e.target.value.replace(/\D/g, ""),
                      )
                    }
                    placeholder={`Default ${DEFAULT_PARENT_CHUNK_OVERLAP}`}
                    disabled={replacing || deleting}
                    className="w-full border border-border rounded-lg px-2.5 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-accent/30 focus:border-accent disabled:opacity-50"
                  />
                </div>
              </div>
              <p className="text-xs font-medium text-ink pt-1">Child chunks (vector store)</p>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs text-muted mb-1">
                    Child max chars
                  </label>
                  <input
                    type="text"
                    inputMode="numeric"
                    value={replaceChildChunkSizeInput}
                    onChange={(e) =>
                      setReplaceChildChunkSizeInput(
                        e.target.value.replace(/\D/g, ""),
                      )
                    }
                    placeholder={`Default ${DEFAULT_CHILD_CHUNK_SIZE}`}
                    disabled={replacing || deleting}
                    className="w-full border border-border rounded-lg px-2.5 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-accent/30 focus:border-accent disabled:opacity-50"
                  />
                </div>
                <div>
                  <label className="block text-xs text-muted mb-1">
                    Child overlap chars
                  </label>
                  <input
                    type="text"
                    inputMode="numeric"
                    value={replaceChildChunkOverlapInput}
                    onChange={(e) =>
                      setReplaceChildChunkOverlapInput(
                        e.target.value.replace(/\D/g, ""),
                      )
                    }
                    placeholder={`Default ${DEFAULT_CHILD_CHUNK_OVERLAP}`}
                    disabled={replacing || deleting}
                    className="w-full border border-border rounded-lg px-2.5 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-accent/30 focus:border-accent disabled:opacity-50"
                  />
                </div>
              </div>
            </div>
          )}
        </div>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 border-t border-border pt-5 mt-5">
          <InfoItem label="File size" value={formatFileSize(doc.file_size)} />
          <InfoItem label="File type" value={doc.content_type} />
          <div>
            <span className="text-xs text-muted">Chunk count</span>
            <p className="text-sm text-ink mt-0.5 font-medium break-words">
              {doc.chunk_count == null
                ? "-"
                : doc.parent_child_chunking
                  ? `${doc.chunk_count} (parent ${doc.parent_chunk_count ?? 0} + child ${doc.child_chunk_count ?? 0})`
                  : String(doc.chunk_count)}
            </p>
            {doc.parent_child_chunking && (
              <p className="text-xs text-muted mt-1">
                Count includes parent rows in DB; only child chunks are embedded.
              </p>
            )}
          </div>
          <InfoItem
            label="Created"
            value={new Date(doc.created_at).toLocaleString("zh-CN")}
          />
          <InfoItem
            label="Updated"
            value={new Date(doc.updated_at).toLocaleString("zh-CN")}
          />
        </div>
      </div>

      {/* ========== file details ========== */}
      <div className="bg-surface rounded-lg border border-border p-6">
        <h2 className="text-lg font-semibold text-ink mb-4">File info</h2>
        <div className="space-y-3">
          <DetailRow label="File path" value={doc.file_path} mono />
          <DetailRow label="File hash (SHA-256)" value={doc.file_hash} mono />
          <DetailRow label="Knowledge base ID" value={String(doc.knowledge_base_id)} />
        </div>
      </div>

      {/* ========== Processing tasks ========== */}
      <div className="bg-surface rounded-lg border border-border p-6">
        <h2 className="text-lg font-semibold text-ink mb-4">
          Processing tasks
          <span className="text-sm font-normal text-muted ml-2">
            ({doc.processing_tasks.length} tasks)
          </span>
        </h2>

        {doc.processing_tasks.length === 0 ? (
          <div className="text-center py-8 text-muted text-sm">
            No processing tasks
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border">
                  <th className="text-left py-2.5 px-3 text-muted font-medium">
                    Task ID
                  </th>
                  <th className="text-left py-2.5 px-3 text-muted font-medium">
                    Status
                  </th>
                  <th className="text-left py-2.5 px-3 text-muted font-medium">
                    Error
                  </th>
                  <th className="text-left py-2.5 px-3 text-muted font-medium">
                    Created
                  </th>
                  <th className="text-left py-2.5 px-3 text-muted font-medium">
                    Updated
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {doc.processing_tasks.map((task) => (
                  <tr key={task.id} className="hover:bg-surface-muted">
                    <td className="py-2.5 px-3 text-ink font-mono">
                      #{task.id}
                    </td>
                    <td className="py-2.5 px-3">
                      <StatusBadge status={task.status} />
                    </td>
                    <td className="py-2.5 px-3 text-muted max-w-xs truncate">
                      {task.error_message || "-"}
                    </td>
                    <td className="py-2.5 px-3 text-muted">
                      {new Date(task.created_at).toLocaleString("zh-CN")}
                    </td>
                    <td className="py-2.5 px-3 text-muted">
                      {new Date(task.updated_at).toLocaleString("zh-CN")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <ConfirmDialog
        open={showDeleteConfirm}
        title="Delete document"
        description={`Are you sure you want to delete document "${doc.file_name}"? This cannot be undone; vectors and the file will be removed.`}
        confirmText="Delete"
        variant="danger"
        loading={deleting}
        onConfirm={handleDelete}
        onCancel={() => setShowDeleteConfirm(false)}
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
