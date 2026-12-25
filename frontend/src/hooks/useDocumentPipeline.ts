/**
 * @fileoverview KB documents: upload → preview → process → poll tasks
 * @description Endpoints: 
 * - POST /api/knowledge-base/{kbId}/documents/upload
 * - POST /api/knowledge-base/{kbId}/documents/preview
 * - POST /api/knowledge-base/{kbId}/documents/process
 * - GET  /api/knowledge-base/{kbId}/documents/tasks?task_ids=
 * Ingested same-name replace uses knowledgeBaseApi.replaceDocument on the document detail page (chunk query); not in this hook.
 * Poll every 3s; clear uploadResults and toast when all done.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import {
  knowledgeBaseApi,
  ApiError,
  type DocumentIngestChunkParams,
  type PreviewResult,
  type TaskStatus,
  type UploadResult,
} from "@/lib/api";
import {
  parseChunkOverlap,
  parseChunkSize,
  parseParentChunkSizeForIngest,
  parseParentChunkOverlapForIngest,
  parseChildChunkSizeForIngest,
  parseChildChunkOverlapForIngest,
} from "@/lib/form-defaults";

export function useDocumentPipeline(
  kbId: number,
  options: {
    /** Refresh KB detail after poll/process */
    fetchKb: () => Promise<void>;
    showToast: (msg: string, type?: "success" | "error" | "info") => void;
    /** Queue task IDs from detail API; auto-poll on mount */
    pendingUploadTaskIds: number[];
    /** When parent-child chunking: set parent/child sizes and overlap */
    parentChildChunking?: boolean;
  },
) {
  const {
    fetchKb,
    showToast,
    pendingUploadTaskIds,
    parentChildChunking = false,
  } = options;

  const [uploading, setUploading] = useState(false);
  const [uploadResults, setUploadResults] = useState<UploadResult[]>([]);
  const [dragOver, setDragOver] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [processing, setProcessing] = useState(false);
  const [pollingTaskIds, setPollingTaskIds] = useState<number[]>([]);
  const pollingRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const [chunkSizeInput, setChunkSizeInput] = useState("");
  const [chunkOverlapInput, setChunkOverlapInput] = useState("");
  const [parentChunkSizeInput, setParentChunkSizeInput] = useState("");
  const [parentChunkOverlapInput, setParentChunkOverlapInput] = useState("");
  const [childChunkSizeInput, setChildChunkSizeInput] = useState("");
  const [childChunkOverlapInput, setChildChunkOverlapInput] = useState("");
  const [previewing, setPreviewing] = useState(false);
  const [previewData, setPreviewData] = useState<Record<number, PreviewResult>>({});
  const [previewError, setPreviewError] = useState("");
  const [showPreview, setShowPreview] = useState(false);
  const [expandedChunks, setExpandedChunks] = useState<Set<string>>(new Set());

  useEffect(() => {
    if (!pendingUploadTaskIds.length) return;
    setPollingTaskIds((prev) => {
      const next = [...prev];
      for (const tid of pendingUploadTaskIds) {
        if (!next.includes(tid)) next.push(tid);
      }
      return next;
    });
  }, [pendingUploadTaskIds]);

  const handleUpload = useCallback(
    async (files: FileList | File[]) => {
      if (!files.length) return;
      setUploading(true);
      try {
        const formData = new FormData();
        Array.from(files).forEach((f) => formData.append("files", f));
        const results = await knowledgeBaseApi.uploadDocuments(kbId, formData);
        setUploadResults(results);
        const skipped = results.filter((r) => r.skip_processing).length;
        const todo = results.filter((r) => !r.skip_processing).length;
        let msg = `Received ${results.length} file(s)`;
        if (skipped && todo) {
          msg += `: ${todo} to process, ${skipped} skipped as identical to existing content`;
        } else if (skipped) {
          msg += `: all identical to existing documents; duplicate processing skipped`;
        } else if (todo) {
          msg += `; preview or submit for processing`;
        }
        showToast(msg, "success");
      } catch (err) {
        showToast(err instanceof ApiError ? err.message : "Upload failed", "error");
      } finally {
        setUploading(false);
      }
    },
    [kbId, showToast],
  );

  const onFileChange = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      if (e.target.files) handleUpload(e.target.files);
      e.target.value = "";
    },
    [handleUpload],
  );

  const onDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragOver(false);
      if (e.dataTransfer.files) handleUpload(e.dataTransfer.files);
    },
    [handleUpload],
  );

  const getIngestChunkParams = useCallback((): DocumentIngestChunkParams => {
    const cs = parseChunkSize(chunkSizeInput);
    const co = parseChunkOverlap(chunkOverlapInput, cs);
    if (!parentChildChunking) {
      return { chunk_size: cs, chunk_overlap: co };
    }
    const ps = parseParentChunkSizeForIngest(parentChunkSizeInput);
    const po = parseParentChunkOverlapForIngest(parentChunkOverlapInput, ps);
    const csz = parseChildChunkSizeForIngest(childChunkSizeInput);
    const coz = parseChildChunkOverlapForIngest(childChunkOverlapInput, csz);
    return {
      chunk_size: cs,
      chunk_overlap: co,
      parent_chunk_size: ps,
      parent_chunk_overlap: po,
      child_chunk_size: csz,
      child_chunk_overlap: coz,
    };
  }, [
    parentChildChunking,
    chunkSizeInput,
    chunkOverlapInput,
    parentChunkSizeInput,
    parentChunkOverlapInput,
    childChunkSizeInput,
    childChunkOverlapInput,
  ]);

  const handlePreview = useCallback(async () => {
    const docIds = uploadResults
      .filter((r) => !r.skip_processing)
      .map((r) => r.upload_id ?? r.document_id)
      .filter((id): id is number => id !== undefined);

    if (!docIds.length) return;

    setPreviewing(true);
    setPreviewError("");
    setPreviewData({});
    const chunk = getIngestChunkParams();
    try {
      const data = await knowledgeBaseApi.previewDocuments(kbId, {
        document_ids: docIds,
        ...chunk,
      });
      setPreviewData(data);
      setShowPreview(true);
    } catch (err) {
      setPreviewError(err instanceof ApiError ? err.message : "Preview failed");
    } finally {
      setPreviewing(false);
    }
  }, [kbId, uploadResults, getIngestChunkParams]);

  const handleProcess = useCallback(async () => {
    const toProcess = uploadResults.filter((r) => !r.skip_processing);
    if (!toProcess.length) return;

    setProcessing(true);
    try {
      const chunk = getIngestChunkParams();
      const res = await knowledgeBaseApi.processDocuments(kbId, {
        upload_results: uploadResults,
        ...chunk,
      });
      const tasks = res.tasks;
      if (tasks.length > 0) {
        setPollingTaskIds(tasks.map((t) => t.task_id));
      } else {
        await fetchKb();
        setUploadResults([]);
      }
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : "Processing failed", "error");
    } finally {
      setProcessing(false);
    }
  }, [kbId, uploadResults, fetchKb, showToast, getIngestChunkParams]);

  useEffect(() => {
    if (pollingTaskIds.length === 0) {
      if (pollingRef.current) clearInterval(pollingRef.current);
      return;
    }

    const poll = async () => {
      try {
        const data = await knowledgeBaseApi.getProcessingTasks(kbId, pollingTaskIds);
        const mapped: Record<number, TaskStatus> = {};
        for (const [k, v] of Object.entries(data)) {
          mapped[Number(k)] = v as TaskStatus;
        }

        await fetchKb();

        const statuses = pollingTaskIds.map((tid) => mapped[tid]);
        const allDone =
          statuses.length === pollingTaskIds.length &&
          statuses.every((t) => t && (t.status === "completed" || t.status === "failed"));
        if (allDone) {
          setPollingTaskIds([]);
          setUploadResults([]);
          showToast("Document processing complete", "success");
        }
      } catch {
        /* ignore single poll failure */
      }
    };

    void poll();
    pollingRef.current = setInterval(() => void poll(), 3000);
    return () => {
      if (pollingRef.current) clearInterval(pollingRef.current);
    };
  }, [pollingTaskIds, kbId, fetchKb, showToast]);

  const toggleChunkExpand = useCallback((key: string) => {
    setExpandedChunks((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }, []);

  return {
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
    handleUpload,
    onFileChange,
    onDrop,
    handlePreview,
    handleProcess,
    toggleChunkExpand,
    setUploadResults,
  };
}
