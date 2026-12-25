/**
 * @fileoverview RAG evaluation task detail page
 * @description Task detail, run evaluation, results; data in useEvaluationTaskDetail
 */

"use client";

import { useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import type { EvaluationTestCase } from "@/lib/api";
import { PATH } from "@/lib/routes";
import {
  METRIC_LABELS,
  evaluationTypeLabel,
  formatJudgeConfigLines,
} from "@/lib/evaluation-metrics";
import { useEvaluationTaskDetail } from "@/hooks/useEvaluationTaskDetail";
import { ArrowLeftIcon } from "@/components/icons";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { Toast } from "@/components/Toast";
import { EvaluationStatusBadge } from "@/components/EvaluationStatusBadge";

function formatScore(v: number | null | undefined): string {
  if (v == null) return "-";
  return (Math.round(v * 1000) / 1000).toFixed(3);
}

export default function EvaluationDetailPage() {
  const params = useParams();
  const taskId = Number(params.id);

  const {
    task,
    results,
    loading,
    error,
    runSubmitting,
    refreshingStatus,
    expandedDetails,
    deleting,
    showDeleteConfirm,
    setShowDeleteConfirm,
    toast,
    setToast,
    importingJson,
    detailJsonFileRef,
    toggleDetail,
    handleRun,
    handleForceRun,
    handleRefreshStatus,
    handleImportJsonFile,
    handleDelete,
  } = useEvaluationTaskDetail(taskId);

  const [showForceRunConfirm, setShowForceRunConfirm] = useState(false);

  const testCaseMap = new Map(
    (task?.test_cases ?? []).map((tc) => [tc.id, tc] as [number, EvaluationTestCase]),
  );

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="animate-pulse text-muted">Loading...</div>
      </div>
    );
  }

  if (!task) {
    return (
      <div className="mx-auto max-w-3xl">
        {error && (
          <div className="mb-6 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-red-700">
            {error}
          </div>
        )}
        <Link href={PATH.evaluation} className="text-sm text-accent hover:underline">
          Back to list
        </Link>
      </div>
    );
  }

  const canRun =
    (task.status === "pending" || task.status === "failed") && !runSubmitting;

  const metrics =
    task.summary && typeof task.summary === "object"
      ? (task.summary as Record<string, unknown>)
      : null;

  const metricsFromRun =
    metrics && Array.isArray(metrics["metrics"])
      ? (metrics["metrics"] as string[])
      : null;
  const effectiveMetricIds =
    task.evaluation_metrics?.length ? task.evaluation_metrics : metricsFromRun;

  const showMetricScore = (metricId: string) =>
    !effectiveMetricIds?.length || effectiveMetricIds.includes(metricId);

  const judgeConfigLines =
    task.judge_config && typeof task.judge_config === "object"
      ? formatJudgeConfigLines(task.judge_config as Record<string, unknown>)
      : [];

  return (
    <div className="mx-auto max-w-4xl">
      <div className="mb-6">
        <Link
          href={PATH.evaluation}
          className="inline-flex items-center gap-1 text-sm text-muted transition-colors hover:text-ink"
        >
          <ArrowLeftIcon className="h-4 w-4" />
          Back to list
        </Link>
        <div className="mt-2 flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-ink">{task.name}</h1>
            <p className="mt-1 text-sm text-muted">{task.description || "No description"}</p>
          </div>
          <div className="flex items-center gap-2">
            <EvaluationStatusBadge status={task.status} />
            {canRun && (
              <button
                type="button"
                onClick={handleRun}
                disabled={runSubmitting}
                className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-accent-hover disabled:opacity-50"
              >
                {runSubmitting ? "Starting…" : "Run evaluation"}
              </button>
            )}
            {task.status === "running" && (
              <>
                <button
                  type="button"
                  onClick={handleRefreshStatus}
                  disabled={refreshingStatus}
                  className="rounded-lg border border-border bg-surface px-4 py-2 text-sm font-medium text-ink transition-colors hover:bg-surface-muted disabled:opacity-50"
                >
                  {refreshingStatus ? "Refreshing…" : "Refresh status"}
                </button>
                <button
                  type="button"
                  onClick={() => setShowForceRunConfirm(true)}
                  disabled={runSubmitting}
                  className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-2 text-sm font-medium text-amber-900 transition-colors hover:bg-amber-100 disabled:opacity-50"
                >
                  {runSubmitting ? "Submitting…" : "Force re-run"}
                </button>
              </>
            )}
            <button
              type="button"
              onClick={() => setShowDeleteConfirm(true)}
              disabled={deleting}
              className="rounded-lg px-4 py-2 text-sm font-medium text-red-600 transition-colors hover:bg-red-50 disabled:opacity-50"
            >
              {deleting ? "Deleting..." : task.status === "running" ? "Force delete" : "Delete"}
            </button>
          </div>
        </div>
      </div>

      {error && (
        <div className="mb-6 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {task.status === "failed" && task.error_message && (
        <div className="mb-6 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {task.error_message}
        </div>
      )}

      <div className="mb-4 grid grid-cols-2 gap-4 sm:grid-cols-3">
        <div className="rounded-xl border border-border bg-surface p-4">
          <p className="text-xs text-muted">Knowledge base</p>
          <p className="mt-1 text-sm font-medium text-ink">
            {task.knowledge_base_id ?? "Not linked"}
          </p>
        </div>
        <div className="rounded-xl border border-border bg-surface p-4">
          <p className="text-xs text-muted">Top-K</p>
          <p className="mt-1 text-sm font-medium text-ink">{task.top_k}</p>
        </div>
        <div className="rounded-xl border border-border bg-surface p-4">
          <p className="text-xs text-muted">Evaluation type</p>
          <p className="mt-1 text-sm font-medium text-ink">
            {evaluationTypeLabel(task.evaluation_type)}
          </p>
        </div>
      </div>

      {judgeConfigLines.length > 0 && (
        <div className="mb-6 rounded-xl border border-border bg-surface p-4">
          <p className="mb-2 text-xs text-muted">Scoring model override (RAGAS)</p>
          <dl className="grid grid-cols-1 gap-1.5 text-sm sm:grid-cols-2">
            {judgeConfigLines.map(({ label, value }, idx) => (
              <div key={`${label}-${idx}`} className="flex flex-wrap gap-x-2">
                <dt className="text-muted">{label}</dt>
                <dd className="font-mono text-xs text-ink break-all">{value}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}

      <div className="mb-6 rounded-xl border border-border bg-surface p-4">
        <p className="mb-2 text-xs text-muted">Selected metrics</p>
        {effectiveMetricIds?.length ? (
          <div className="flex flex-wrap gap-2">
            {effectiveMetricIds.map((id) => (
              <span
                key={id}
                className="inline-flex items-center rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-800"
              >
                {METRIC_LABELS[id] ?? id}
              </span>
            ))}
          </div>
        ) : (
          <p className="text-sm text-muted">After completion, the summary lists metrics that were computed.</p>
        )}
      </div>

      {task.status !== "running" && (
        <div className="mb-6 flex flex-wrap items-center gap-3 rounded-xl border border-border bg-surface p-4">
          <input
            ref={detailJsonFileRef}
            type="file"
            accept=".json,application/json"
            className="hidden"
            onChange={handleImportJsonFile}
          />
          <button
            type="button"
            disabled={importingJson}
            onClick={() => detailJsonFileRef.current?.click()}
            className="text-sm font-medium text-accent hover:text-accent-hover disabled:opacity-50"
          >
            {importingJson ? "Importing…" : "Append test cases from JSON"}
          </button>
          <span className="text-xs text-muted">Same format as new evaluation; import disabled while running</span>
        </div>
      )}

      {task.test_cases && task.test_cases.length > 0 && (
        <div className="mb-6 overflow-hidden rounded-xl border border-border bg-surface">
          <div className="border-b border-border bg-surface-muted px-4 py-3">
            <h3 className="font-semibold text-ink">Test cases</h3>
          </div>
          <div className="divide-y divide-border">
            {task.test_cases.map((tc, idx) => (
              <div key={tc.id} className="p-4">
                <div className="mb-2">
                  <p className="text-xs text-muted">Question #{idx + 1}</p>
                  <p className="mt-0.5 text-sm text-ink">{tc.query}</p>
                </div>
                {tc.reference && (
                  <div>
                    <p className="text-xs text-muted">Reference answer</p>
                    <p className="mt-0.5 text-sm text-muted">{tc.reference}</p>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {results.length > 0 && (
        <div className="overflow-hidden rounded-xl border border-border bg-surface">
          <div className="border-b border-border bg-surface-muted px-4 py-3">
            <h3 className="font-semibold text-ink">Evaluation results</h3>
          </div>
          <div className="divide-y divide-border">
            {results.map((r, idx) => {
              const tc = r.test_case_id ? testCaseMap.get(r.test_case_id) : null;
              const contextsKey = `${r.id}-contexts`;
              const judgeKey = `${r.id}-judge`;
              const contextsExpanded = expandedDetails.has(contextsKey);
              const judgeExpanded = expandedDetails.has(judgeKey);
              const hasContexts = r.retrieved_contexts && (r.retrieved_contexts as unknown[]).length > 0;
              const hasJudgeDetails = r.judge_details && Object.keys(r.judge_details as object).length > 0;
              return (
                <div key={r.id} className="p-4 transition-colors hover:bg-surface-muted/50">
                  <div className="mb-2 flex items-center justify-between">
                    <span className="text-xs text-muted">Result #{idx + 1}</span>
                  </div>
                  {tc && (
                    <div className="mb-2 rounded-lg bg-surface-muted p-2">
                      <p className="text-xs text-muted">Test question</p>
                      <p className="mt-0.5 text-sm text-ink">{tc.query}</p>
                      {tc.reference && (
                        <>
                          <p className="mt-2 text-xs text-muted">Reference answer</p>
                          <p className="mt-0.5 text-sm text-muted">{tc.reference}</p>
                        </>
                      )}
                    </div>
                  )}
                  {r.generated_answer && (
                    <div className="mb-2">
                      <p className="text-xs text-muted">Generated answer</p>
                      <p className="mt-0.5 whitespace-pre-wrap text-sm text-ink">
                        {r.generated_answer}
                      </p>
                    </div>
                  )}
                  <div className="mb-2 flex flex-wrap gap-3 text-xs">
                    {showMetricScore("context_relevance") && r.context_relevance != null && (
                      <span className="text-muted">
                        Context relevance: {formatScore(r.context_relevance)}
                      </span>
                    )}
                    {showMetricScore("faithfulness") && r.faithfulness != null && (
                      <span className="text-muted">Faithfulness: {formatScore(r.faithfulness)}</span>
                    )}
                    {showMetricScore("answer_relevance") && r.answer_relevance != null && (
                      <span className="text-muted">
                        Answer relevance: {formatScore(r.answer_relevance)}
                      </span>
                    )}
                    {showMetricScore("context_recall") && r.context_recall != null && (
                      <span className="text-muted">Recall: {formatScore(r.context_recall)}</span>
                    )}
                    {showMetricScore("context_precision") && r.context_precision != null && (
                      <span className="text-muted">Precision: {formatScore(r.context_precision)}</span>
                    )}
                    {showMetricScore("answer_correctness") &&
                      r.judge_details &&
                      typeof (r.judge_details as Record<string, unknown>).answer_correctness ===
                        "number" && (
                        <span className="text-muted">
                          Answer correctness:{" "}
                          {formatScore(
                            (r.judge_details as Record<string, unknown>).answer_correctness as number,
                          )}
                        </span>
                      )}
                  </div>
                  {(hasContexts || hasJudgeDetails) && (
                    <div className="mt-2 space-y-2">
                      {hasContexts && (
                        <div>
                          <button
                            type="button"
                            onClick={() => toggleDetail(contextsKey)}
                            className="text-xs text-accent hover:underline"
                          >
                            {contextsExpanded ? "Collapse" : "Expand"} retrieval context
                          </button>
                          {contextsExpanded && (
                            <div className="mt-1 max-h-48 overflow-y-auto whitespace-pre-wrap rounded bg-surface-muted p-2 text-xs text-ink">
                              {(r.retrieved_contexts as string[]).map((ctx, i) => (
                                <div
                                  key={i}
                                  className="mb-2 border-b border-border pb-2 last:border-0"
                                >
                                  {typeof ctx === "string" ? ctx : JSON.stringify(ctx)}
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                      )}
                      {hasJudgeDetails && (
                        <div>
                          <button
                            type="button"
                            onClick={() => toggleDetail(judgeKey)}
                            className="text-xs text-accent hover:underline"
                          >
                            {judgeExpanded ? "Collapse" : "Expand"} judge details
                          </button>
                          {judgeExpanded && (
                            <pre className="mt-1 max-h-48 overflow-y-auto rounded bg-surface-muted p-2 text-xs text-ink">
                              {JSON.stringify(r.judge_details, null, 2)}
                            </pre>
                          )}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {results.length === 0 && task.status === "completed" && (
        <div className="rounded-xl border border-border bg-surface p-8 text-center text-muted">
          No evaluation results yet
        </div>
      )}

      {results.length === 0 && (task.status === "pending" || task.status === "running") && (
        <div className="rounded-xl border border-border bg-surface p-8 text-center text-muted">
          {task.status === "running"
            ? "Evaluation is running in the background. Click Refresh status above when done."
            : "Click Run evaluation to start"}
        </div>
      )}

      {results.length === 0 && task.status === "failed" && (
        <div className="rounded-xl border border-border bg-surface p-8 text-center text-muted">
          Evaluation failed with no results
        </div>
      )}

      <ConfirmDialog
        open={showForceRunConfirm}
        title="Force re-run"
        description="Use when a task stays Running but has stopped (e.g. after a backend restart). Resets to pending and re-queues. Do not use if evaluation is still running."
        confirmText="Force re-run"
        variant="default"
        loading={runSubmitting}
        onConfirm={() => {
          void handleForceRun().finally(() => setShowForceRunConfirm(false));
        }}
        onCancel={() => setShowForceRunConfirm(false)}
      />

      <ConfirmDialog
        open={showDeleteConfirm}
        title={task.status === "running" ? "Force delete evaluation task" : "Delete evaluation task"}
        description={
          task.status === "running"
            ? `Task "${task.name}" is running. Force delete removes the task and data immediately; a background process may still run briefly. Continue?`
            : `Are you sure you want to delete evaluation task "${task.name}"? This cannot be undone; test cases and results will be removed.`
        }
        confirmText={task.status === "running" ? "Force delete" : "Delete"}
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
