# Evaluation module

## Table of contents

- [Overview](#overview)
- [API endpoints](#api-endpoints)
- [Evaluation flow](#evaluation-flow)
- [RAGAS metrics](#ragas-metrics)
- [Key code](#key-code)

## Overview

The evaluation module provides automated RAG evaluation using the RAGAS metric suite.

**Source**: `app/modules/evaluation/`

## API endpoints

| Method | Endpoint | Function |
|--------|----------|----------|
| GET | `/api/evaluation/types` | Available evaluation types/metrics |
| POST | `/api/evaluation` | Create evaluation task |
| GET | `/api/evaluation` | Task list |
| GET | `/api/evaluation/resolve/{task_id}` | Resolve task (e.g. frontend routing) |
| GET | `/api/evaluation/{task_id}` | Task detail |
| DELETE | `/api/evaluation/{task_id}` | Delete task |
| POST | `/api/evaluation/{task_id}/test-cases/import` | Batch import test cases |
| POST | `/api/evaluation/{task_id}/run` | Trigger evaluation |
| GET | `/api/evaluation/{task_id}/results` | Evaluation results list |

## Evaluation flow

```
┌─────────────────────────────────────────────────────────────────┐
│  1. Create task                                                  │
│     EvaluationTask + EvaluationTestCase (question + reference)   │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  2. Trigger (POST /{task_id}/run)                                  │
│     background_tasks.add_task(run_evaluation_task)               │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  3. Process each test case                                       │
│                                                                  │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ 3.1 Retrieve → retrieve_for_context (dense vector, Native) │  │
│  │ 3.2 Generate → LLM (temperature=0) answer from context     │  │
│  │ 3.3 Score → RAGAS Strict JSON metrics                       │  │
│  └────────────────────────────────────────────────────────────┘  │
│                              │                                   │
│                              ▼                                   │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  4. Aggregate score                                              │
│     ragas_score = (context_relevance + faithfulness +            │
│                    answer_relevance) / 3                         │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  5. Pass criteria                                                │
│     pass_rate = share of metrics ≥ 0.6                           │
└─────────────────────────────────────────────────────────────────┘
```

## RAGAS metrics

### Metric types

| Metric | Description | Range |
|--------|-------------|-------|
| **faithfulness** | Answer grounded in context | [0, 1] |
| **answer_relevance** | Answer relevance to question | [0, 1] |
| **context_relevance** | Overall context relevance | [0, 1] |
| **context_precision** | Context precision | [0, 1] |
| **context_recall** | Context recall | [0, 1] |
| **answer_correctness** | Answer correctness (needs reference) | [0, 1] |

### Evaluation types

| Type | Retrieval | Generation | Metrics |
|------|-----------|------------|---------|
| `full` | Yes | Yes | All 6 metrics |
| `retrieval` | Yes | No | context_relevance, context_precision, context_recall |
| `generation` | Yes | Yes | faithfulness, answer_relevance |

### Strict JSON prompt

RAGAS evaluation requires pure JSON output to avoid parse failures:

```
Given the question and context, respond with a STRICT JSON object:
{
  "faithfulness": float,
  "answer_relevance": float
}
Do not include any other text.
```

## Key code

### evaluation_service.py

```python
async def run_evaluation_task(task_id: int, db: Session):
    """Background evaluation task"""
    task = db.query(EvaluationTask).get(task_id)
    test_cases = task.test_cases

    for test_case in test_cases:
        # Retrieval (evaluation_service._retrieve → chat.rag.retrieval_core)
        retrieved_docs = _retrieve(
            test_case.query, vector_store, top_k, db, task.knowledge_base_id
        )

        # Generation
        generated_answer = _generate_answer(
            test_case.question,
            retrieved_docs,
            llm
        )

        # Scoring
        scores = _evaluate_with_ragas(
            question=test_case.question,
            answer=generated_answer,
            context=retrieved_docs,
            ground_truth=test_case.ground_truth,
            eval_type=task.evaluation_type
        )

        # Save result
        result = EvaluationResult(
            test_case_id=test_case.id,
            **scores
        )
        db.add(result)

    db.commit()
```

### ragas_eval.py

```python
def _evaluate_with_ragas(
    question: str,
    answer: str,
    context: list[str],
    ground_truth: str,
    eval_type: str
) -> dict:
    """RAGAS Strict JSON scoring"""

    if eval_type in ("full", "generation"):
        # faithfulness + answer_relevance
        prompt = build_ragas_prompt(question, answer, context)
        response = llm.invoke(prompt)
        scores = parse_strict_json(response)  # strict JSON parse

    if eval_type in ("full", "retrieval"):
        # context_relevance + context_precision + context_recall
        scores.update(compute_retrieval_scores(question, context, ground_truth))

    return scores
```