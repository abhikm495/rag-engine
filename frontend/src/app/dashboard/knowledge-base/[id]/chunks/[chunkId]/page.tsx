/**
 * Citation chunk detail (linked from chat references)
 */

"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { knowledgeBaseApi, ApiError, type ChunkDetail } from "@/lib/api";
import { PATH } from "@/lib/routes";

export default function ChunkDetailPage() {
  const params = useParams();
  const searchParams = useSearchParams();
  const kbId = Number(Array.isArray(params.id) ? params.id[0] : params.id);
  const chunkId = decodeURIComponent(
    String(Array.isArray(params.chunkId) ? params.chunkId[0] : params.chunkId),
  );

  const [data, setData] = useState<ChunkDetail | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const chat = searchParams.get("chat");
  const backHref =
    chat && /^\d+$/.test(chat)
      ? `${PATH.chat}?chat=${encodeURIComponent(chat)}`
      : null;

  const load = useCallback(async () => {
    if (!Number.isFinite(kbId) || kbId < 1 || !chunkId) {
      setError("Invalid link");
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    try {
      setData(await knowledgeBaseApi.getChunk(kbId, chunkId));
    } catch (e) {
      setData(null);
      setError(e instanceof ApiError ? e.message : "Failed to load");
    } finally {
      setLoading(false);
    }
  }, [kbId, chunkId]);

  useEffect(() => {
    void load();
  }, [load]);

  const meta = data?.chunk_metadata;
  const childText =
    meta && typeof meta.page_content === "string" ? meta.page_content : "";
  const parentText = data?.parent_page_content?.trim() ?? "";
  const isChild = Boolean(data?.parent_chunk_id);
  /** Without ?chat, show parent chunk; from chat use ?pc=1 when parent-child expansion succeeded */
  const showParentSection =
    Boolean(parentText) &&
    (!chat || searchParams.get("pc") === "1");

  return (
    <div className="mx-auto max-w-3xl px-4 py-8">
      {backHref ? (
        <Link
          href={backHref}
          className="mb-4 inline-block text-sm font-medium text-accent hover:underline"
        >
          ← Back to chat
        </Link>
      ) : null}
      <h1 className="mb-2 text-lg font-semibold text-ink">Citation chunk detail</h1>
      {loading && <p className="text-sm text-muted">Loading…</p>}
      {error && <p className="text-sm text-red-600">{error}</p>}
      {!loading && !error && data && (
        <div className="mt-4 space-y-4 rounded-xl border border-border bg-surface p-4 shadow-sm">
          <div className="text-xs text-muted">
            <div>Knowledge base ID: {data.kb_id}</div>
            <div className="mt-1 truncate font-mono text-[11px]" title={data.id}>
              Chunk ID: {data.id}
            </div>
            <div className="mt-1">Document ID: {data.document_id}</div>
            <div className="mt-1 truncate" title={data.file_name}>
              File: {data.file_name}
            </div>
            {data.document_file_path ? (
              <div
                className="mt-1 truncate text-muted"
                title={data.document_file_path}
              >
                Storage path: {data.document_file_path}
              </div>
            ) : null}
            {showParentSection && data.parent_chunk_id ? (
              <div
                className="mt-1 truncate font-mono text-[11px]"
                title={data.parent_chunk_id}
              >
                Parent chunk ID: {data.parent_chunk_id}
              </div>
            ) : null}
          </div>
          {showParentSection ? (
            <div>
              <div className="mb-1 text-xs font-medium text-muted">Parent chunk (full text)</div>
              <pre className="max-h-[min(70vh,32rem)] overflow-auto whitespace-pre-wrap rounded-lg bg-surface-muted p-3 text-sm text-ink">
                {parentText}
              </pre>
            </div>
          ) : null}
          <div>
            <div className="mb-1 text-xs font-medium text-muted">
              {isChild ? "Child chunk excerpt" : "Full excerpt"}
            </div>
            <pre className="max-h-[min(70vh,32rem)] overflow-auto whitespace-pre-wrap rounded-lg bg-surface-muted p-3 text-sm text-ink">
              {childText || "(no content)"}
            </pre>
          </div>
          {data.document_id ? (
            <Link
              href={PATH.documentDetail(data.kb_id, data.document_id)}
              className="inline-block text-sm text-accent hover:underline"
            >
              View source document →
            </Link>
          ) : null}
        </div>
      )}
    </div>
  );
}
