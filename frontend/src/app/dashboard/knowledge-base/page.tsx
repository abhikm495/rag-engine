/**
 * @fileoverview Knowledge base list page
 * @description List the user's knowledge bases
 *
 * Features:
 * - Card list of knowledge bases
 * - New knowledge base
 * - ViewKnowledge baseDetails
 * - Edit knowledge base
 * - Delete with confirmation
 */

"use client";
import { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import { knowledgeBaseApi, KnowledgeBase, ApiError } from "@/lib/api";
import { PATH } from "@/lib/routes";
import { PlusIcon, BookIcon, FileIcon } from "@/components/icons";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { Toast } from "@/components/Toast";

export default function KnowledgeBasePage() {
  // ==================== State ====================

  /** Knowledge base list */
  const [list, setList] = useState<KnowledgeBase[]>([]);
  /** Loading state */
  const [loading, setLoading] = useState(true);
  /** Error */
  const [error, setError] = useState("");
  /** Knowledge base ID being deleted */
  const [deleting, setDeleting] = useState<number | null>(null);
  /** Delete confirmation dialog */
  const [confirmDelete, setConfirmDelete] = useState<KnowledgeBase | null>(null);
  /** Toast */
  const [toast, setToast] = useState({
    msg: "",
    type: "success" as "success" | "error" | "info",
    show: false,
  });

  // ==================== Helpers ====================

  /** Show toast */
  const showToast = useCallback(
    (msg: string, type: "success" | "error" | "info" = "error") => {
      setToast({ msg, type, show: true });
    },
    [],
  );

  // ==================== Data loading ====================

  /**
   * Fetch knowledge base list
   */
  const fetchList = useCallback(async () => {
    try {
      setError("");
      const data = await knowledgeBaseApi.list();
      setList(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load list");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchList();
  }, [fetchList]);

  // ==================== Event handlers ====================

  /**
   * Confirm knowledge base deletion
   */
  const doDelete = useCallback(async () => {
    if (!confirmDelete) return;
    const kb = confirmDelete;
    setDeleting(kb.id);
    try {
      await knowledgeBaseApi.delete(kb.id);
      setList((prev) => prev.filter((item) => item.id !== kb.id));
      showToast("Knowledge baseDeleted", "success");
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : "Delete failed", "error");
    } finally {
      setDeleting(null);
      setConfirmDelete(null);
    }
  }, [confirmDelete, showToast]);

  // ==================== Render ====================

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="animate-pulse text-muted">Loading...</div>
      </div>
    );
  }

  return (
    <div className="max-w-5xl mx-auto">
      {/* ========== Page header ========== */}
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-ink">Knowledge bases</h1>
          <p className="text-sm text-muted mt-1">
            Manage knowledge bases, upload documents, and chat
          </p>
        </div>
        <Link
          href={PATH.knowledgeBaseNew}
          className="inline-flex items-center gap-2 bg-accent text-surface px-4 py-2.5 rounded-lg text-sm font-medium hover:bg-accent-hover transition-colors"
        >
          <PlusIcon className="w-4 h-4" />
          New knowledge base
        </Link>
      </div>

      {/* ========== Error message ========== */}
      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg mb-6 text-sm">
          {error}
        </div>
      )}

      {/* ========== Empty state ========== */}
      {list.length === 0 && !error ? (
        <div className="bg-surface rounded-xl border border-border p-12 text-center">
          <div className="w-16 h-16 bg-surface-muted rounded-2xl flex items-center justify-center mx-auto mb-4">
            <BookIcon className="w-8 h-8 text-muted" />
          </div>
          <h3 className="text-lg font-semibold text-ink mb-2">
            No knowledge bases yet
          </h3>
          <p className="text-muted mb-6 text-sm">
            Create your first knowledge base to upload documents and chat
          </p>
          <Link
            href={PATH.knowledgeBaseNew}
            className="inline-flex items-center gap-2 bg-accent text-surface px-4 py-2.5 rounded-lg text-sm font-medium hover:bg-accent-hover transition-colors"
          >
            <PlusIcon className="w-4 h-4" />
            Create knowledge base
          </Link>
        </div>
      ) : (
        /* ========== Knowledge base card grid ========== */
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {list.map((kb) => (
            <div
              key={kb.id}
              className="bg-surface rounded-xl border border-border p-5 hover:shadow-md transition-shadow group"
            >
              {/* Title */}
              <div className="flex items-start justify-between mb-3">
                <Link
                  href={PATH.knowledgeBaseDetail(kb.id)}
                  className="text-base font-semibold text-ink hover:text-accent transition-colors line-clamp-1"
                >
                  {kb.name}
                </Link>
              </div>

              {/* Description */}
              <p className="text-sm text-muted mb-3 line-clamp-2 min-h-[2.5rem]">
                {kb.description || "No description"}
              </p>

              {/* Metadata */}
              <div className="flex items-center gap-3 text-xs text-muted mb-4">
                <span className="inline-flex items-center gap-1">
                  <FileIcon className="w-3.5 h-3.5" />
                  {kb.documents?.length ?? 0} document(s)
                </span>
                <span>
                  Created {new Date(kb.created_at).toLocaleDateString("en-US")}
                </span>
              </div>

              {/* Actions */}
              <div className="flex items-center gap-2 pt-3 border-t border-border">
                <Link
                  href={PATH.knowledgeBaseDetail(kb.id)}
                  className="flex-1 text-center py-1.5 text-sm text-accent hover:bg-accent-muted rounded-lg transition-colors"
                >
                  Details
                </Link>
                <Link
                  href={PATH.knowledgeBaseEdit(kb.id)}
                  className="flex-1 text-center py-1.5 text-sm text-muted hover:bg-surface-muted rounded-lg transition-colors"
                >
                  Edit
                </Link>
                <button
                  onClick={() => setConfirmDelete(kb)}
                  disabled={deleting === kb.id}
                  className="flex-1 text-center py-1.5 text-sm text-red-500 hover:bg-red-50 rounded-lg transition-colors disabled:opacity-50"
                >
                  {deleting === kb.id ? "Deleting..." : "Delete"}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* ========== Delete confirmation dialog ========== */}
      <ConfirmDialog
        open={!!confirmDelete}
        title="Delete knowledge base"
        description={`Are you sure you want to delete knowledge base "${confirmDelete?.name}"? This cannot be undone; documents and vectors will be removed.`}
        confirmText="Delete"
        variant="danger"
        loading={deleting !== null}
        onConfirm={doDelete}
        onCancel={() => setConfirmDelete(null)}
      />

      {/* ========== Toast ========== */}
      <Toast
        message={toast.msg}
        type={toast.type}
        visible={toast.show}
        onClose={() => setToast((p) => ({ ...p, show: false }))}
      />
    </div>
  );
}
