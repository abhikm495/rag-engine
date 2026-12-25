"""
RAG evaluation execution service
================
Per case: retrieve → generate → RAGAS score → persist.
Scores only; no pass/fail aggregate.
"""

import asyncio
import logging
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
from typing import Any, Dict, List, Optional

from langchain_core.messages import HumanMessage
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from datetime import datetime

from app.db.session import SessionLocal
from app.models.base import BEIJING_TZ
from app.models.evaluation import EvaluationResult, EvaluationTask, EvaluationTestCase
from app.models.knowledge import Document, KnowledgeBase
from app.modules.evaluation.evaluation_config import (
    AVG_SUMMARY_KEYS,
    EVAL_GENERATE_TIMEOUT_SEC,
    EVAL_RAGAS_SAMPLE_TOTAL_TIMEOUT_SEC,
    EVAL_RETRIEVE_TIMEOUT_SEC,
    EVALUATION_TYPE_NEEDS_GENERATION,
    EVALUATION_TYPE_NEEDS_RETRIEVAL,
    SCORE_KEYS,
    resolve_metrics,
)
from app.shared.embedding.embedding_factory import EmbeddingsFactory
from app.shared.llm.llm_factory import LLMFactory
from app.shared.vector_store import VectorStoreFactory
from app.modules.chat.rag.retrieval_core import retrieve_for_context, truncate_to_top_k
from app.shared.ai_runtime_loader import AiRuntimeNotConfigured
from app.schemas.ai_runtime import AiRuntimeSettings
from app.shared.ai_runtime_context import get_ai_runtime
from app.shared.ai_runtime_scope import ai_runtime_scope
from app.modules.evaluation.judge_runtime import merge_ai_runtime_for_judge

# RAGAS collections + strict metrics in this module
_RAGAS_AVAILABLE = False
_RAGAS_IMPORT_ERROR: Optional[str] = None
try:
    import ragas.metrics.collections  # noqa: F401

    _RAGAS_AVAILABLE = True
except ImportError as e:
    _RAGAS_IMPORT_ERROR = str(e)

def _empty_score_row() -> dict:
    """Placeholder when RAGAS missing (same keys as evaluate_metrics_sample)."""
    return {k: None for k in SCORE_KEYS}


def _evaluation_task_still_present(db: Session, task_id: int) -> bool:
    """
    Whether task row still exists (force delete stops worker).
    Scalar SELECT to avoid stale identity map.
    """
    pk = db.scalar(select(EvaluationTask.id).where(EvaluationTask.id == task_id))
    return pk is not None


def _call_sync_with_timeout(fn: Any, timeout_sec: float, label: str) -> Any:
    """Run sync vector/LLM in thread with timeout."""
    with ThreadPoolExecutor(max_workers=1) as ex:
        fut = ex.submit(fn)
        try:
            return fut.result(timeout=timeout_sec)
        except FuturesTimeout:
            logging.warning("%s exceeded %s s; aborted wait", label, timeout_sec)
            raise TimeoutError(f"{label} timed out ({int(timeout_sec)} s)") from None


def _retrieve(
    query: str,
    vector_store: Any,
    top_k: int,
    db: Session,
    kb_id: int,
) -> List[str]:
    """
    Retrieval: same native path as chat (vector + multi-query in retrieval_core).
    """

    def _inner() -> List[str]:
        pairs = [(kb_id, vector_store)]
        docs = retrieve_for_context(
            db=db,
            vector_store_pairs=pairs,
            kb_ids_for_corpus=[kb_id],
            queries=[query],
            multi_kb=False,
            top_k=top_k,
            hybrid=False,
            hybrid_vector_weight=0.5,
        )
        docs = truncate_to_top_k(docs, top_k)
        return [d.page_content for d in docs]

    return _call_sync_with_timeout(
        _inner,
        float(EVAL_RETRIEVE_TIMEOUT_SEC),
        "Vector retrieval",
    )


def _generate_answer(query: str, contexts: List[str], llm: Any) -> str:
    """
    Generation from context.
    Answer from context only; say when insufficient.
    """
    if not contexts:
        return "Cannot answer: context is empty."

    context_text = "\n\n---\n\n".join(contexts)
    prompt = f"""You are a careful QA assistant. Answer strictly from the context below.
If context is insufficient, say you cannot determine from context.
Do not invent or use outside knowledge.

Context:
{context_text}

Question:{query}

    Give a concise accurate answer:"""

    def _inner() -> str:
        response = llm.invoke([HumanMessage(content=prompt)])
        if hasattr(response, "content"):
            return response.content
        return str(response)

    return _call_sync_with_timeout(
        _inner,
        float(EVAL_GENERATE_TIMEOUT_SEC),
        "Answer generation",
    )


def _evaluate_with_ragas(
    question: str,
    contexts: List[str],
    answer: str,
    ground_truth: str,
    metrics_to_use: List[str],
    judge_runtime: Optional[AiRuntimeSettings] = None,
) -> dict:
    """RAGAS ascore per sample (strict prompts + retry)."""
    from app.modules.evaluation.ragas_eval import (
        build_metric_instances,
        build_ragas_dependencies,
        evaluate_metrics_sample,
        metrics_need_embeddings,
    )

    if not metrics_to_use:
        return _empty_score_row()

    if not _RAGAS_AVAILABLE:
        logging.warning(
            "RAGAS not installed; run: pip install ragas datasets."
            f"Import error: {_RAGAS_IMPORT_ERROR or 'unknown'}"
        )
        return {
            **_empty_score_row(),
            "error": f"RAGAS not installed: {_RAGAS_IMPORT_ERROR or 'run pip install ragas datasets'}",
        }

    async def _run() -> dict:
        need_emb = metrics_need_embeddings(metrics_to_use)
        llm, emb = build_ragas_dependencies(need_emb, ai_override=judge_runtime)
        inst = build_metric_instances(llm, emb, metrics_to_use)
        return await asyncio.wait_for(
            evaluate_metrics_sample(
                inst,
                user_input=question,
                response=answer or "",
                retrieved_contexts=contexts,
                reference=ground_truth or "",
            ),
            timeout=float(EVAL_RAGAS_SAMPLE_TOTAL_TIMEOUT_SEC),
        )

    try:
        return asyncio.run(_run())
    except TimeoutError as e:
        logging.warning(
            "RAGAS sample total time exceeded %s s: %s",
            EVAL_RAGAS_SAMPLE_TOTAL_TIMEOUT_SEC,
            e,
        )
        return {
            **_empty_score_row(),
            "error": f"RAGAS scoring total timeout ({EVAL_RAGAS_SAMPLE_TOTAL_TIMEOUT_SEC} s)",
        }
    except Exception as e:
        logging.exception("RAGAS evaluation error: %s", e)
        return {**_empty_score_row(), "error": str(e)}


def run_evaluation_task(task_id: int) -> None:
    """
    Background evaluation entry point.

    Steps:
    1. Load task and cases
    2. Load vector store when KB set
    3. Per case: retrieve → generate → score → save
    4. Aggregate summary and status
    """
    db: Session = SessionLocal()
    try:
        # 1. Load task and cases
        task = db.query(EvaluationTask).filter(EvaluationTask.id == task_id).first()
        if not task:
            return

        test_cases = (
            db.query(EvaluationTestCase)
            .filter(EvaluationTestCase.task_id == task_id)
            .order_by(EvaluationTestCase.id)
            .all()
        )

        if not test_cases:
            task.status = "completed"  # type: ignore
            task.summary = {"total": 0, "message": "No test cases"}  # type: ignore
            db.commit()
            return

        uid: Optional[int] = task.created_by  # type: ignore[assignment]
        if not uid and task.knowledge_base_id:
            kb_u = (
                db.query(KnowledgeBase)
                .filter(KnowledgeBase.id == task.knowledge_base_id)
                .first()
            )
            if kb_u:
                uid = kb_u.user_id  # type: ignore

        if not uid:
            task.status = "failed"  # type: ignore
            task.error_message = "Cannot resolve owner; cannot load model config"  # type: ignore
            db.commit()
            return

        task.status = "running"  # type: ignore
        db.commit()

        try:
            with ai_runtime_scope(db, uid):
                _run_evaluation_body(db, task_id, task, test_cases)
        except AiRuntimeNotConfigured as e:
            try:
                db.rollback()
            except Exception:
                pass
            task = db.query(EvaluationTask).filter(EvaluationTask.id == task_id).first()
            if task:
                task.status = "failed"  # type: ignore
                task.error_message = e.detail  # type: ignore
                db.commit()
            return

    except IntegrityError:
        try:
            db.rollback()
        except Exception:
            pass
        if not _evaluation_task_still_present(db, task_id):
            logging.info(
                "Evaluation task id=%s deleted; FK ignored; worker exiting",
                task_id,
            )
            return
        raise
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass
        task = db.query(EvaluationTask).filter(EvaluationTask.id == task_id).first()
        if task:
            try:
                task.status = "failed"  # type: ignore
                task.error_message = str(e)  # type: ignore
                db.commit()
            except Exception:
                db.rollback()
        raise
    finally:
        db.close()


def _run_evaluation_body(
    db: Session,
    task_id: int,
    task: EvaluationTask,
    test_cases: List[EvaluationTestCase],
) -> None:
    """
    Run evaluation task
    """
    if not _evaluation_task_still_present(db, task_id):
        logging.info("Evaluation task id=%s deleted; stopping", task_id)
        return

    # 2. Load vector store and LLM when KB is set
    vector_store = None
    if task.knowledge_base_id:
        kb = (
            db.query(KnowledgeBase)
            .filter(KnowledgeBase.id == task.knowledge_base_id)
            .first()
        )
        if kb:
            docs = (
                db.query(Document)
                .filter(Document.knowledge_base_id == task.knowledge_base_id)
                .all()
            )
            if docs:
                embeddings = EmbeddingsFactory.create()
                vector_store = VectorStoreFactory.create(
                    collection_name=f"kb_{task.knowledge_base_id}",
                    embedding_function=embeddings,
                )

    # Generation LLM (non-streaming, temperature=0)
    llm = LLMFactory.create(temperature=0, streaming=False)

    if not _RAGAS_AVAILABLE:
        logging.warning(
            "RAGAS missing: retrieval/generation run without scores."
            "Run: pip install ragas datasets"
        )

    top_k = task.top_k or 5
    eval_type = (task.evaluation_type or "full").lower()
    needs_retrieval = EVALUATION_TYPE_NEEDS_RETRIEVAL.get(eval_type, True)
    needs_generation = EVALUATION_TYPE_NEEDS_GENERATION.get(eval_type, True)
    raw_em = getattr(task, "evaluation_metrics", None)
    try:
        metrics_for_type = resolve_metrics(eval_type, raw_em)
    except ValueError as e:
        task.status = "failed"  # type: ignore
        task.error_message = str(e)  # type: ignore
        db.commit()
        return

    start_time = time.time()
    score_lists: Dict[str, List[float]] = {k: [] for k in SCORE_KEYS}

    judge_rt = merge_ai_runtime_for_judge(get_ai_runtime(), getattr(task, "judge_config", None))

    # 3. Per test case: retrieve → generate (if needed) → score → save
    for tc in test_cases:
        if not _evaluation_task_still_present(db, task_id):
            logging.info("Evaluation task id=%s deleted; stopping", task_id)
            return

        # Heartbeat updated_at for stale running detection
        task = db.get(EvaluationTask, task_id)
        if task is None:
            logging.info("Evaluation task id=%s deleted; stopping", task_id)
            return
        task.updated_at = datetime.now(BEIJING_TZ)  # type: ignore[assignment]
        db.add(task)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if not _evaluation_task_still_present(db, task_id):
                logging.info("Evaluation task id=%s deleted; stopping", task_id)
                return
            raise

        retrieved_contexts: List[str] = []
        generated_answer: Optional[str] = "" if not needs_generation else None
        try:
            # 3a. Retrieve
            if vector_store and needs_retrieval and task.knowledge_base_id is not None:
                retrieved_contexts = _retrieve(
                    tc.query, vector_store, top_k, db, task.knowledge_base_id
                )

            # 3b. Generate (skipped for retrieval-only type)
            if needs_generation:
                generated_answer = _generate_answer(tc.query, retrieved_contexts, llm)
            else:
                generated_answer = ""

            # 3c. Score (metrics per evaluation type)
            scores = _evaluate_with_ragas(
                question=tc.query,
                contexts=retrieved_contexts,
                answer=generated_answer or "",
                ground_truth=tc.reference or "",
                metrics_to_use=metrics_for_type,
                judge_runtime=judge_rt,
            )
        except TimeoutError as e:
            logging.warning("Evaluation case id=%s timed out: %s", tc.id, e)
            scores = {**_empty_score_row(), "error": str(e)}
            if generated_answer is None:
                generated_answer = ""

        for k in SCORE_KEYS:
            v = scores.get(k)
            if v is not None:
                try:
                    score_lists[k].append(float(v))
                except (TypeError, ValueError):
                    pass

        if not _evaluation_task_still_present(db, task_id):
            logging.info("Evaluation task id=%s deleted; aborting result write", task_id)
            return

        # 3d. Persist result columns; answer_correctness etc. in judge_details
        def _mask_score(name: str) -> Optional[float]:
            return scores.get(name) if name in metrics_for_type else None

        result = EvaluationResult(
            task_id=task_id,
            test_case_id=tc.id,
            retrieved_contexts=retrieved_contexts,
            generated_answer=generated_answer,
            context_relevance=_mask_score("context_relevance"),
            faithfulness=_mask_score("faithfulness"),
            answer_relevance=_mask_score("answer_relevance"),
            context_recall=_mask_score("context_recall"),
            context_precision=_mask_score("context_precision"),
            ragas_score=None,
            passed=None,
            judge_details={
                k: v
                for k, v in scores.items()
                if k
                in set(metrics_for_type)
                | {"error", "skipped", "answer_correctness"}
            },
        )
        try:
            db.add(result)
            db.commit()
        except IntegrityError:
            db.rollback()
            if not _evaluation_task_still_present(db, task_id):
                logging.info(
                    "Evaluation task id=%s deleted after scoring; skip result write",
                    task_id,
                )
                return
            raise

    if not _evaluation_task_still_present(db, task_id):
        logging.info("Evaluation task id=%s deleted; skip summary", task_id)
        return

    # 4. Aggregate summary
    duration = time.time() - start_time
    n = len(test_cases)

    base_summary: dict = {
        "total": n,
        "duration_seconds": round(duration, 2),
        "evaluation_type": eval_type,
        "metrics": metrics_for_type,
    }
    jc = getattr(task, "judge_config", None)
    if jc:
        base_summary["judge_config"] = jc
    if not _RAGAS_AVAILABLE:
        base_summary["warning"] = (
            "RAGAS not installed; cannot score. Run: pip install ragas datasets"
        )
    for k, label in AVG_SUMMARY_KEYS.items():
        vals = score_lists[k]
        if vals:
            base_summary[label] = round(sum(vals) / len(vals), 4)

    task = db.get(EvaluationTask, task_id)
    if task is None:
        logging.info("Evaluation task id=%s deleted; skip summary", task_id)
        return

    task.summary = base_summary  # type: ignore
    task.status = "completed"  # type: ignore
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if not _evaluation_task_still_present(db, task_id):
            logging.info("Evaluation task id=%s deleted; skip completion write", task_id)
            return
        raise
