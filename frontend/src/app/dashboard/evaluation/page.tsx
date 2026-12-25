/**
 * @fileoverview RAG evaluation task list page
 * @description Evaluation task list with create and run
 */

"use client";
import { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import { evaluationApi, EvaluationTask, ApiError } from "@/lib/api";
import { formatMetricsChips, evaluationTypeLabel } from "@/lib/evaluation-metrics";
import { PATH } from "@/lib/routes";
import { PlusIcon, ChartBarIcon } from "@/components/icons";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { Toast } from "@/components/Toast";
import { EvaluationStatusBadge } from "@/components/EvaluationStatusBadge";

export default function EvaluationPage() {
  const [list, setList] = useState<EvaluationTask[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [deleting, setDeleting] = useState<number | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<EvaluationTask | null>(null);
  const [toast, setToast] = useState({
    msg: "",
    type: "success" as "success" | "error" | "info",
    show: false,
  });

  const showToast = useCallback(
    (msg: string, type: "success" | "error" | "info" = "error") => {
      setToast({ msg, type, show: true });
    },
    [],
  );

  const fetchList = useCallback(async () => {
    try {
      setError("");
      const data = await evaluationApi.list();
      setList(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load evaluation tasks");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchList();
  }, [fetchList]);

  const doDelete = useCallback(async () => {
    if (!confirmDelete) return;
    const t = confirmDelete;
    setDeleting(t.id);
    try {
      await evaluationApi.delete(t.id, {
        force: t.status === "running",
      });
      setList((prev) => prev.filter((item) => item.id !== t.id));
      showToast("Evaluation task deleted", "success");
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : "Delete failed", "error");
    } finally {
      setDeleting(null);
      setConfirmDelete(null);
    }
  }, [confirmDelete, showToast]);

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="animate-pulse text-muted">Loading...</div>
      </div>
    );
  }

  return (
    <div className="max-w-5xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-ink">RAG evaluation</h1>
          <p className="text-sm text-muted mt-1">
            Create tasks and measure retrieval and generation with RAGAS and related metrics
          </p>
        </div>
        <Link
          href={PATH.evaluationNew}
          className="inline-flex items-center gap-2 bg-accent text-surface px-4 py-2.5 rounded-lg text-sm font-medium hover:bg-accent-hover transition-colors"
        >
          <PlusIcon className="w-4 h-4" />
          New evaluation
        </Link>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg mb-6 text-sm">
          {error}
        </div>
      )}

      {list.length === 0 && !error ? (
        <div className="bg-surface rounded-xl border border-border p-12 text-center">
          <div className="w-16 h-16 bg-surface-muted rounded-2xl flex items-center justify-center mx-auto mb-4">
            <ChartBarIcon className="w-8 h-8 text-muted" />
          </div>
          <h3 className="text-lg font-semibold text-ink mb-2">
            No evaluation tasks yet
          </h3>
          <p className="text-muted mb-6 text-sm">
            Create an evaluation task, add test cases, and measure RAG quality on your knowledge base
          </p>
          <Link
            href={PATH.evaluationNew}
            className="inline-flex items-center gap-2 bg-accent text-surface px-4 py-2.5 rounded-lg text-sm font-medium hover:bg-accent-hover transition-colors"
          >
            <PlusIcon className="w-4 h-4" />
            New evaluation
          </Link>
        </div>
      ) : (
        <div className="stagger-reveal grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {list.map((task) => (
            <div
              key={task.id}
              className="rounded-xl border border-border bg-surface p-5 transition-shadow hover:shadow-md"
            >
              <div className="mb-3 flex items-start justify-between gap-2">
                <Link
                  href={PATH.evaluationDetail(task.id)}
                  className="line-clamp-1 text-base font-semibold text-ink transition-colors hover:text-accent"
                >
                  {task.name}
                </Link>
                <EvaluationStatusBadge status={task.status} className="shrink-0" />
              </div>
              <p className="text-sm text-muted mb-3 line-clamp-2 min-h-[2.5rem]">
                {task.description || "No description"}
              </p>
              <div className="flex items-center gap-2 text-xs text-muted mb-2">
                <span>Top-K: {task.top_k}</span>
                <span>Type: {evaluationTypeLabel(task.evaluation_type)}</span>
              </div>
              <p
                className={`text-xs mb-4 line-clamp-2 ${
                  task.evaluation_metrics?.length
                    ? "text-slate-600"
                    : "text-muted"
                }`}
                title={
                  task.evaluation_metrics?.length
                    ? formatMetricsChips(task.evaluation_metrics)
                    : undefined
                }
              >
                Metrics:{" "}
                {task.evaluation_metrics?.length
                  ? formatMetricsChips(task.evaluation_metrics)
                  : "type default"}
              </p>
              <div className="flex items-center gap-2 pt-3 border-t border-border">
                <Link
                  href={PATH.evaluationDetail(task.id)}
                  className="flex-1 text-center py-1.5 text-sm text-accent hover:bg-accent-muted rounded-lg transition-colors"
                >
                  Details
                </Link>
                <button
                  onClick={() => setConfirmDelete(task)}
                  disabled={deleting === task.id}
                  className="flex-1 text-center py-1.5 text-sm text-red-500 hover:bg-red-50 rounded-lg transition-colors disabled:opacity-50"
                >
                  {deleting === task.id
                    ? "Deleting..."
                    : task.status === "running"
                      ? "Force delete"
                      : "Delete"}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      <ConfirmDialog
        open={!!confirmDelete}
        title={
          confirmDelete?.status === "running"
            ? "Force delete evaluation task"
            : "Delete evaluation task"
        }
        description={
          confirmDelete?.status === "running"
            ? `Task "${confirmDelete.name}" is running. Force delete removes it immediately; a background process may still run briefly. Continue?`
            : `Are you sure you want to delete the evaluation task "${confirmDelete?.name}"? This cannot be undone; test cases and results will be removed.`
        }
        confirmText={confirmDelete?.status === "running" ? "Force delete" : "Delete"}
        variant="danger"
        loading={deleting !== null}
        onConfirm={doDelete}
        onCancel={() => setConfirmDelete(null)}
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
