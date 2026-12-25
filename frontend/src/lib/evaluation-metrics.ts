/** Frontend fallback when API unavailable (matches ALLOWED_METRICS) */
export const DEFAULT_ALLOWED_METRICS: readonly string[] = [
  "faithfulness",
  "answer_relevance",
  "context_precision",
  "context_recall",
  "context_relevance",
  "answer_correctness",
];

/** Matches METRICS_ALLOWED_BY_TYPE: metrics per evaluation type */
export const METRICS_BY_EVAL_TYPE: Record<string, readonly string[]> = {
  full: [...DEFAULT_ALLOWED_METRICS],
  retrieval: ["context_relevance", "context_precision", "context_recall"],
  generation: ["faithfulness", "answer_relevance", "answer_correctness"],
};

/**
 * RAG metric display names (match ALLOWED_METRICS keys)
 */
export const METRIC_LABELS: Record<string, string> = {
  faithfulness: "Faithfulness",
  answer_relevance: "Answer relevance",
  context_precision: "Context precision",
  context_recall: "Context recall",
  context_relevance: "Context relevance",
  answer_correctness: "Answer correctness",
};

export function metricLabel(id: string): string {
  return METRIC_LABELS[id] ?? id;
}

/** Short labels for lists */
export function formatMetricsChips(ids: string[] | null | undefined): string {
  if (!ids?.length) return "";
  return ids.map(metricLabel).join(" · ");
}

/** Evaluation type API value → UI label (new tasks are full pipeline; historical types may still appear) */
export function evaluationTypeLabel(type: string | null | undefined): string {
  const t = (type ?? "").toLowerCase();
  if (t === "full") return "Full retrieval & generation";
  if (t === "retrieval") return "Retrieval evaluation";
  if (t === "generation") return "Generation evaluation";
  return type ?? "";
}

const JUDGE_FIELD_LABELS: Record<string, string> = {
  chat_provider: "Judge chat",
  embeddings_provider: "Judge embeddings",
  openai_api_base: "OpenAI Base",
  openai_api_key: "API key (chat)",
  openai_model: "OpenAI model",
  openai_embeddings_api_base: "Embeddings API base",
  openai_embeddings_api_key: "API key (embeddings)",
  openai_embeddings_model: "Embeddings model",
  ollama_api_base: "Ollama URL",
  ollama_model: "Ollama model",
  ollama_embeddings_api_base: "Embeddings Ollama URL",
  ollama_embeddings_model: "Embeddings model",
};

function maskSecret(raw: string): string {
  if (raw.length <= 8) return "••••••••";
  return `${raw.slice(0, 4)}…${raw.slice(-4)}(saved)`;
}

function formatJudgeValue(key: string, raw: string): string {
  if (key === "chat_provider" || key === "embeddings_provider") {
    if (raw === "openai") return "OpenAI-compatible";
    if (raw === "ollama") return "Ollama";
  }
  if (key === "openai_api_key" || key === "openai_embeddings_api_key") {
    return maskSecret(raw);
  }
  return raw;
}

/** Summarize saved judge_config on task */
export function formatJudgeConfigLines(
  cfg: Record<string, unknown> | null | undefined,
): { label: string; value: string }[] {
  if (!cfg || typeof cfg !== "object") return [];
  const out: { label: string; value: string }[] = [];
  for (const [k, v] of Object.entries(cfg)) {
    if (v === null || v === undefined || v === "") continue;
    const label = JUDGE_FIELD_LABELS[k] ?? k;
    const s = typeof v === "string" ? v : String(v);
    out.push({ label, value: formatJudgeValue(k, s) });
  }
  return out;
}
