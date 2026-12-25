/**
 * Parse QA evaluation cases from JSON for new tasks and format help.
 * Top-level array or object with test_cases, items, qa, or examples.
 * Question fields: query | question | q | input; Reference answer fields: reference | answer | ref | output | expected_answer
 */

import type { EvaluationTestCaseCreate } from "@/lib/api";

function pickStr(
  row: Record<string, unknown>,
  keys: string[],
): string | undefined {
  for (const k of keys) {
    const v = row[k];
    if (typeof v === "string" && v.trim()) return v.trim();
    if (typeof v === "number" && Number.isFinite(v)) return String(v);
  }
  return undefined;
}

/**
 * @param raw - JSON string
 * @returns cases with non-empty query
 * @throws Error on parse failure or invalid shape
 */
export function parseEvaluationQaJson(raw: string): EvaluationTestCaseCreate[] {
  let data: unknown;
  try {
    data = JSON.parse(raw);
  } catch {
    throw new Error("Invalid JSON. Check brackets and quotes.");
  }

  let list: unknown[];
  if (Array.isArray(data)) {
    list = data;
  } else if (data && typeof data === "object") {
    const o = data as Record<string, unknown>;
    if (Array.isArray(o.test_cases)) list = o.test_cases;
    else if (Array.isArray(o.items)) list = o.items;
    else if (Array.isArray(o.qa)) list = o.qa;
    else if (Array.isArray(o.examples)) list = o.examples;
    else {
      throw new Error(
        "Expected an array or an object with test_cases, items, qa, or examples",
      );
    }
  } else {
    throw new Error("Invalid JSON structure");
  }

  const out: EvaluationTestCaseCreate[] = [];
  for (const item of list) {
    if (!item || typeof item !== "object") continue;
    const row = item as Record<string, unknown>;
    const query = pickStr(row, ["query", "question", "q", "input"]);
    if (!query) continue;
    const refRaw = pickStr(row, [
      "reference",
      "answer",
      "ref",
      "output",
      "expected_answer",
    ]);
    out.push({
      query,
      reference: refRaw ?? "",
    });
  }

  if (out.length === 0) {
    throw new Error("No valid test cases parsed (each needs a non-empty question)");
  }
  return out;
}

export const EVALUATION_QA_JSON_EXAMPLE = `[
  {
    "query": "What is your refund policy?",
    "reference": "You may request a no-questions refund within 7 days of delivery."
  },
  {
    "question": "Which payment methods do you accept?",
    "answer": "We accept WeChat Pay, Alipay, and UnionPay."
  }
]`;
