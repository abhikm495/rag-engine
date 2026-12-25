/**
 * @fileoverview Evaluation task detail page data and actions
 * @description APIs: 
 * - GET /api/evaluation/{id}(direct GET; no resolve dedupe to avoid stale in-flight after POST /run)
 * - GET /api/evaluation/{id}/results
 * - POST /api/evaluation/{id}/run
 * - POST /api/evaluation/{id}/test-cases/import
 * - DELETE /api/evaluation/{id}
 * No auto polling; Refresh status fetches task and results.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { useRouter } from "next/navigation";
import { evaluationApi, ApiError, type EvaluationResult, type EvaluationTask } from "@/lib/api";
import { PATH } from "@/lib/routes";
import { parseEvaluationQaJson } from "@/lib/evaluation-import";
import {
  addMissingIdToStorage,
  knownMissingTaskIds,
  readMissingIdsFromStorage,
  removeMissingIdFromStorage,
} from "@/lib/evaluation-task-utils";

export function useEvaluationTaskDetail(taskId: number) {
  const router = useRouter();

  /** Concurrent fetches: keep only latest result */
  const fetchTaskGenRef = useRef(0);

  const [task, setTask] = useState<EvaluationTask | null>(null);
  const [results, setResults] = useState<EvaluationResult[]>([]);
  const [loading, setLoading] = useState(true);
  const [runSubmitting, setRunSubmitting] = useState(false);
  const [refreshingStatus, setRefreshingStatus] = useState(false);
  const [error, setError] = useState("");
  const [expandedDetails, setExpandedDetails] = useState<Set<string>>(new Set());
  const [deleting, setDeleting] = useState(false);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [toast, setToast] = useState({
    msg: "",
    type: "success" as "success" | "error" | "info",
    show: false,
  });
  const [importingJson, setImportingJson] = useState(false);
  const detailJsonFileRef = useRef<HTMLInputElement>(null);

  const showToastMsg = useCallback(
    (msg: string, type: "success" | "error" | "info" = "error") => {
      setToast({ msg, type, show: true });
    },
    [],
  );

  const toggleDetail = useCallback((key: string) => {
    setExpandedDetails((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }, []);

  const fetchTask = useCallback(async () => {
    const gen = ++fetchTaskGenRef.current;
    try {
      const t = await evaluationApi.get(taskId);
      if (gen !== fetchTaskGenRef.current) return t;
      setTask(t);
      knownMissingTaskIds.delete(taskId);
      removeMissingIdFromStorage(taskId);
      return t;
    } catch (err) {
      if (gen !== fetchTaskGenRef.current) return null;
      if (err instanceof ApiError && err.status === 404) {
        knownMissingTaskIds.add(taskId);
        addMissingIdToStorage(taskId);
        router.replace(PATH.evaluation);
        return null;
      }
      setError(err instanceof ApiError ? err.message : "Failed to load task");
      return null;
    }
  }, [taskId, router]);

  const fetchResults = useCallback(async () => {
    try {
      const r = await evaluationApi.getResults(taskId);
      setResults(r);
    } catch {
      setResults([]);
    }
  }, [taskId]);

  const refreshTaskAndResults = useCallback(async () => {
    const t = await fetchTask();
    await fetchResults();
    return t;
  }, [fetchTask, fetchResults]);

  useEffect(() => {
    if (Number.isNaN(taskId)) {
      router.replace(PATH.evaluation);
      return;
    }

    if (knownMissingTaskIds.has(taskId) || readMissingIdsFromStorage().has(taskId)) {
      setLoading(false);
      router.replace(PATH.evaluation);
      return;
    }

    fetchTaskGenRef.current += 1;

    let cancelled = false;

    (async () => {
      setLoading(true);
      setError("");
      try {
        const t = await fetchTask();
        if (cancelled) return;
        if (!t) return;
        await fetchResults();
      } catch (err) {
        if (cancelled) return;
        setError(err instanceof ApiError ? err.message : "Failed to load task");
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [taskId, router, fetchTask, fetchResults]);

  const handleRun = useCallback(async () => {
    flushSync(() => {
      setRunSubmitting(true);
      setError("");
    });
    try {
      await evaluationApi.run(taskId);
      // Update UI immediately after API returns
      setTask((prev) => (prev ? { ...prev, status: "running" } : prev));
      showToastMsg("Submitted; task is running in the background", "success");
      await fetchTask();
      await fetchResults();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Run failed");
      await fetchTask();
    } finally {
      setRunSubmitting(false);
    }
  }, [taskId, fetchTask, fetchResults, showToastMsg]);

  /** When stuck Running (e.g. backend restart), POST .../run?force=true */
  const handleForceRun = useCallback(async () => {
    flushSync(() => {
      setRunSubmitting(true);
      setError("");
    });
    try {
      await evaluationApi.run(taskId, { force: true });
      setTask((prev) => (prev ? { ...prev, status: "pending" } : prev));
      showToastMsg("Re-queued; starting soon", "success");
      await fetchTask();
      await fetchResults();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Run failed");
      await fetchTask();
    } finally {
      setRunSubmitting(false);
    }
  }, [taskId, fetchTask, fetchResults, showToastMsg]);

  const handleRefreshStatus = useCallback(async () => {
    flushSync(() => setRefreshingStatus(true));
    try {
      await refreshTaskAndResults();
    } finally {
      setRefreshingStatus(false);
    }
  }, [refreshTaskAndResults]);

  const handleImportJsonFile = useCallback(
    async (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0];
      e.target.value = "";
      if (!file) return;
      setImportingJson(true);
      try {
        const text = await file.text();
        const parsed = parseEvaluationQaJson(text);
        const res = await evaluationApi.importTestCases(taskId, {
          test_cases: parsed,
        });
        await fetchTask();
        showToastMsg(
          `Imported ${res.imported} case(s)${res.skipped ? `, skipped ${res.skipped} empty question(s)` : ""}`,
          "success",
        );
      } catch (err) {
        showToastMsg(err instanceof ApiError ? err.message : String(err), "error");
      } finally {
        setImportingJson(false);
      }
    },
    [taskId, fetchTask, showToastMsg],
  );

  const handleDelete = useCallback(async () => {
    setDeleting(true);
    try {
      await evaluationApi.delete(taskId, {
        force: task?.status === "running",
      });
      showToastMsg("Evaluation task deleted", "success");
      setTimeout(() => router.replace(PATH.evaluation), 400);
    } catch (err) {
      showToastMsg(err instanceof ApiError ? err.message : "Delete failed", "error");
      setDeleting(false);
    }
  }, [taskId, task?.status, router, showToastMsg]);

  return {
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
    showToastMsg,
    toggleDetail,
    handleRun,
    handleForceRun,
    handleRefreshStatus,
    handleImportJsonFile,
    handleDelete,
  };
}
