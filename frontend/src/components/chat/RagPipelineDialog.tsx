/**
 * @fileoverview Floating retrieval/embedding pipeline panel
 * @description Show steps after send; auto-collapse when answer streams; expand manually anytime
 */

"use client";

import { useMemo } from "react";
import type { RagPipelineOptions } from "@/lib/api";
import type { RagPipelineStep } from "./types";
import { RagProgressPanel } from "./RagProgressPanel";

/** Matches RagOptionsBar toggles: hide SSE steps for disabled modules (older backends may send all steps) */
const STEP_ID_REQUIRES_OPTION: Partial<Record<string, keyof RagPipelineOptions>> = {
  query_preprocess: "query_rewrite",
  multi_route: "multi_route",
  parent_child: "parent_child",
  rerank: "rerank",
};

export function filterRagPipelineStepsByOptions(
  steps: RagPipelineStep[],
  opts: RagPipelineOptions,
): RagPipelineStep[] {
  return steps.filter((s) => {
    const optKey = STEP_ID_REQUIRES_OPTION[s.id];
    if (!optKey) return true;
    return Boolean(opts[optKey]);
  });
}

type RagPipelineDialogProps = {
  open: boolean;
  expanded: boolean;
  steps: RagPipelineStep[];
  ragOptions: RagPipelineOptions;
  onToggleExpanded: () => void;
};

export function RagPipelineDialog({
  open,
  expanded,
  steps,
  ragOptions,
  onToggleExpanded,
}: RagPipelineDialogProps) {
  const visibleSteps = useMemo(
    () => filterRagPipelineStepsByOptions(steps, ragOptions),
    [steps, ragOptions],
  );

  if (!open || visibleSteps.length === 0) return null;

  return (
    <div
      className="animate-fade-in pointer-events-auto fixed bottom-[5.5rem] left-3 right-3 z-40 flex justify-center md:bottom-8 md:left-auto md:right-6 md:justify-end"
      role="dialog"
      aria-label="Embedding retrieval progress"
    >
      <div className="pointer-events-auto w-full max-w-md shadow-lg shadow-black/10 dark:shadow-black/40">
        <RagProgressPanel
          steps={visibleSteps}
          collapsed={!expanded}
          onToggleCollapsed={onToggleExpanded}
        />
      </div>
    </div>
  );
}
