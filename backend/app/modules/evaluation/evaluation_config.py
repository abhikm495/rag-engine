"""
RAG evaluation: types and metrics mapping
=========================================
1. full: retrieval + generation + all metrics
2. retrieval: retrieval-side metrics only
3. generation: retrieval + generation metrics (still needs context)
When evaluation_metrics is set: compute only that subset (must be in ALLOWED_METRICS).
"""

from typing import List, Literal, Optional, Tuple

EvaluationTypeLiteral = Literal["full", "retrieval", "generation"]

EVALUATION_TYPES: List[str] = ["full", "retrieval", "generation"]

RETRIEVAL_METRICS = ["context_relevance", "context_precision", "context_recall"]
GENERATION_METRICS = ["faithfulness", "answer_relevance"]
FULL_METRICS = RETRIEVAL_METRICS + GENERATION_METRICS + ["answer_correctness"]

ALLOWED_METRICS: List[str] = [
    "faithfulness",
    "answer_relevance",
    "context_precision",
    "context_recall",
    "context_relevance",
    "answer_correctness",
]
ALLOWED_METRICS_SET = frozenset(ALLOWED_METRICS)

METRICS_ALLOWED_BY_TYPE: dict[str, frozenset[str]] = {
    "full": ALLOWED_METRICS_SET,
    "retrieval": frozenset(RETRIEVAL_METRICS),
    "generation": frozenset(GENERATION_METRICS + ["answer_correctness"]),
}

SCORE_KEYS: Tuple[str, ...] = (
    "context_relevance",
    "faithfulness",
    "answer_relevance",
    "context_precision",
    "context_recall",
    "answer_correctness",
)

# Pipeline timeouts (seconds)
EVAL_RETRIEVE_TIMEOUT_SEC: int = 120
EVAL_GENERATE_TIMEOUT_SEC: int = 180
EVAL_RAGAS_ASCORE_CALL_TIMEOUT_SEC: int = 120
EVAL_RAGAS_SAMPLE_TOTAL_TIMEOUT_SEC: int = 600
EVAL_HTTP_TIMEOUT_SEC: int = 120

AVG_SUMMARY_KEYS: dict[str, str] = {
    "context_relevance": "avg_context_relevance",
    "faithfulness": "avg_faithfulness",
    "answer_relevance": "avg_answer_relevance",
    "context_precision": "avg_context_precision",
    "context_recall": "avg_context_recall",
    "answer_correctness": "avg_answer_correctness",
}

EVALUATION_TYPE_METRICS: dict[str, List[str]] = {
    "full": FULL_METRICS,
    "retrieval": RETRIEVAL_METRICS,
    "generation": GENERATION_METRICS + ["answer_correctness"],
}

EVALUATION_TYPE_NEEDS_RETRIEVAL: dict[str, bool] = {
    "full": True,
    "retrieval": True,
    "generation": True,
}

EVALUATION_TYPE_NEEDS_GENERATION: dict[str, bool] = {
    "full": True,
    "retrieval": False,
    "generation": True,
}


def get_metrics_for_type(eval_type: str) -> List[str]:
    """Metrics for an evaluation type."""
    return list(EVALUATION_TYPE_METRICS.get(eval_type, FULL_METRICS))


def validate_metric_list(names: List[str]) -> List[str]:
    """Non-empty, deduped, allowed metric names."""
    if not names:
        raise ValueError("evaluation_metrics must not be empty")
    seen: set[str] = set()
    out: List[str] = []
    for raw in names:
        n = (raw or "").strip().lower().replace("-", "_")
        if not n:
            continue
        if n not in ALLOWED_METRICS_SET:
            raise ValueError(
                f"Unsupported metric: {raw!r}; allowed: {sorted(ALLOWED_METRICS_SET)}"
            )
        if n not in seen:
            seen.add(n)
            out.append(n)
    if not out:
        raise ValueError("evaluation_metrics resolved to empty list")
    return out


def validate_metrics_for_eval_type(eval_type: str, names: List[str]) -> List[str]:
    """Ensure metrics are allowed for the evaluation type."""
    et = (eval_type or "full").strip().lower()
    allowed = METRICS_ALLOWED_BY_TYPE.get(et) or ALLOWED_METRICS_SET
    bad = [n for n in names if n not in allowed]
    if bad:
        raise ValueError(
            f"Evaluation type '{et}' cannot use metrics {bad}; allowed: {sorted(allowed)}"
        )
    return names


def resolve_metrics(
    eval_type: str,
    selected: Optional[List[str]],
) -> List[str]:
    """Custom metrics when selected is set; otherwise defaults for eval_type."""
    if selected is not None and len(selected) > 0:
        normalized = validate_metric_list(selected)
        return validate_metrics_for_eval_type(eval_type, normalized)
    return get_metrics_for_type(eval_type)


def get_evaluation_types_config() -> List[dict]:
    """Evaluation type metadata for the API / frontend."""
    return [
        {
            "type": "full",
            "label": "Full evaluation",
            "description": "Retrieval + generation; choose any RAGAS metric",
            "metrics": FULL_METRICS,
            "allowed_metrics": sorted(METRICS_ALLOWED_BY_TYPE["full"]),
            "needs_retrieval": True,
            "needs_generation": True,
        },
        {
            "type": "retrieval",
            "label": "Retrieval evaluation",
            "description": "Retrieval only: context relevance, precision, recall",
            "metrics": RETRIEVAL_METRICS,
            "allowed_metrics": sorted(METRICS_ALLOWED_BY_TYPE["retrieval"]),
            "needs_retrieval": True,
            "needs_generation": False,
        },
        {
            "type": "generation",
            "label": "Generation evaluation",
            "description": "Retrieval + generation: faithfulness, answer relevance, correctness, etc.",
            "metrics": EVALUATION_TYPE_METRICS["generation"],
            "allowed_metrics": sorted(METRICS_ALLOWED_BY_TYPE["generation"]),
            "needs_retrieval": True,
            "needs_generation": True,
        },
    ]