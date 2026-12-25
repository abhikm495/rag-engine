/**
 * @fileoverview References panel
 * @description citation snippets in RAG chat with links to chunk detail
 */

"use client";

import { useState } from "react";
import Link from "next/link";
import { Citation } from "@/lib/api";
import { PATH } from "@/lib/routes";

interface CitationsProps {
  /** Citation list */
  citations: Citation[];
  /** when set, citation links include ?chat= for back navigation */
  chatId?: number;
}

function chunkDetailHref(meta: Record<string, unknown>, chatId?: number): string | null {
  const kb = meta.kb_id;
  const cid = meta.chunk_id;
  if (typeof kb !== "number" && typeof kb !== "string") return null;
  const kbNum = typeof kb === "number" ? kb : parseInt(String(kb), 10);
  if (!Number.isFinite(kbNum)) return null;
  if (cid === undefined || cid === null || cid === "") return null;
  const base = PATH.chunkDetail(kbNum, String(cid));
  const q: string[] = [];
  if (chatId != null && Number.isFinite(chatId)) {
    q.push(`chat=${chatId}`);
  }
  // pc=1 on link only when parent-child expansion applied; then detail shows parent
  if (meta.expanded_from_child === true) {
    q.push("pc=1");
  }
  return q.length ? `${base}?${q.join("&")}` : base;
}

/**
 * References component
 * @description retrieved citation snippets
 */
export function Citations({ citations, chatId }: CitationsProps) {
  const [open, setOpen] = useState(false);

  if (!citations || citations.length === 0) {
    return null;
  }

  const count = citations.length;

  return (
    <div className="mt-3 border-t border-border pt-3">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center gap-2 rounded-lg text-left transition-colors hover:bg-surface-muted/80"
        aria-expanded={open}
        aria-controls="citation-sources-list"
        id="citation-sources-toggle"
      >
        <span
          className={`flex h-6 w-6 flex-shrink-0 items-center justify-center rounded-md text-muted transition-transform duration-200 ${
            open ? "rotate-90" : ""
          }`}
          aria-hidden
        >
          <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" strokeWidth={2} stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" d="m8.25 4.5 7.5 7.5-7.5 7.5" />
          </svg>
        </span>
        <span className="text-xs font-medium text-muted">
          References
          <span className="ml-1.5 font-normal text-muted/80">（{count})</span>
        </span>
        <span className="ml-auto text-[10px] text-muted/70">{open ? "Collapse" : "Expand"}</span>
      </button>

      <div
        id="citation-sources-list"
        role="region"
        aria-labelledby="citation-sources-toggle"
        className={`grid transition-[grid-template-rows] duration-200 ease-out ${
          open ? "grid-rows-[1fr]" : "grid-rows-[0fr]"
        }`}
      >
        <div className="min-h-0 overflow-hidden">
          <div className="space-y-2 pt-2">
            {citations.map((citation) => {
              const href = chunkDetailHref(citation.metadata, chatId);
              return (
                <div
                  key={citation.index}
                  className="text-xs rounded border border-border bg-surface-muted p-2"
                >
                  <div className="flex items-start gap-2">
                    <span className="inline-flex h-4 w-4 flex-shrink-0 items-center justify-center rounded bg-accent-muted text-[10px] font-medium text-accent">
                      {citation.index}
                    </span>
                    <span className="line-clamp-2 text-muted">
                      {citation.page_content.substring(0, 150)}
                      {citation.page_content.length > 150 ? "..." : ""}
                    </span>
                  </div>
                  {(() => {
                    const src =
                      citation.metadata?.source ??
                      citation.metadata?.file_name ??
                      citation.metadata?.filename;
                    return src ? (
                      <div className="mt-1 truncate text-[10px] text-muted/80" title={String(src)}>
                        Source: {String(src)}
                      </div>
                    ) : null;
                  })()}
                  {href ? (
                    <div className="mt-1.5">
                      <Link
                        href={href}
                        className="text-[10px] font-medium text-accent hover:underline"
                      >
                        View citation detail
                      </Link>
                    </div>
                  ) : null}
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
