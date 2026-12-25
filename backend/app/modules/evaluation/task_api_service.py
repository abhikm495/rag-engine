"""
Evaluation task HTTP use cases
================
Create, list, import cases, detail, delete, run, results; decoupled from RAGAS runner.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import List

from fastapi import BackgroundTasks
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ResourceNotFoundError
from app.models.base import BEIJING_TZ
from app.models.evaluation import EvaluationTask, EvaluationTestCase
from app.modules.evaluation.evaluation_config import resolve_metrics
from app.modules.evaluation.repository import EvaluationRepository
from app.schemas.evaluation import (
    EvaluationResolveResponse,
    EvaluationTaskCreate,
    EvaluationTaskResponse,
    TestCaseBatchImport,
    TestCaseBatchImportResult,
)
from app.modules.evaluation import run_evaluation_task

# Stale running tasks: no updated_at heartbeat within threshold (see evaluation loop)
_STALE_RUNNING_MINUTES = 90


def _is_stale_running(
    task: EvaluationTask, minutes: int = _STALE_RUNNING_MINUTES
) -> bool:
    """
    Whether a running task is stale (no updated_at within threshold)
    """

    if task.status != "running":
        return False
    u = task.updated_at
    if u is None:
        return True
    now = datetime.now(BEIJING_TZ)
    if u.tzinfo is None:
        u = u.replace(tzinfo=BEIJING_TZ)
    return now - u > timedelta(minutes=minutes)


def create_task(
    db: Session, user_id: int, task_in: EvaluationTaskCreate
) -> EvaluationTask:
    """
    Create evaluation task with test cases.
    When knowledge_base_id is set, verify KB belongs to user.
    """
    repo = EvaluationRepository(db)
    if task_in.knowledge_base_id:
        if not repo.get_owned_kb(task_in.knowledge_base_id, user_id):
            raise ResourceNotFoundError("Knowledge base not found or access denied")

    try:
        resolve_metrics(task_in.evaluation_type, task_in.evaluation_metrics)
    except ValueError as e:
        raise BadRequestError(str(e)) from e

    jc_dict = None
    if task_in.judge_config is not None:
        jc_dict = task_in.judge_config.model_dump(exclude_none=True)
        jc_dict = {k: v for k, v in jc_dict.items() if v != ""}
        if not jc_dict:
            jc_dict = None

    task = EvaluationTask(
        name=task_in.name,
        description=task_in.description,
        knowledge_base_id=task_in.knowledge_base_id,
        top_k=task_in.top_k,
        evaluation_type=task_in.evaluation_type,
        evaluation_metrics=task_in.evaluation_metrics,
        judge_config=jc_dict,
        status="pending",
        created_by=user_id,
    )
    repo.add_task(task)
    db.commit()
    db.refresh(task)

    for tc_in in task_in.test_cases:
        tc = EvaluationTestCase(
            task_id=task.id,
            query=tc_in.query,
            reference=tc_in.reference,
            source="manual",
        )
        repo.add_test_case(tc)
    db.commit()
    db.refresh(task)
    return task


def list_tasks(
    db: Session, user_id: int, skip: int = 0, limit: int = 100
) -> List[EvaluationTask]:
    """List evaluation tasks for user with pagination"""
    return EvaluationRepository(db).list_tasks(user_id, skip=skip, limit=limit)


def import_test_cases(
    db: Session, user_id: int, task_id: int, body: TestCaseBatchImport
) -> TestCaseBatchImportResult:
    """
    Append test cases to existing task (same JSON shape as create).
    Cannot import while running; empty queries skipped.
    """
    repo = EvaluationRepository(db)
    task = repo.get_task_for_user(task_id, user_id, with_test_cases=False)
    if not task:
        raise ResourceNotFoundError("Evaluation task not found")
    if task.status == "running":
        raise BadRequestError("Task is running; cannot import test cases")

    imported = 0
    skipped = 0
    for tc_in in body.test_cases:
        q = (tc_in.query or "").strip()
        if not q:
            skipped += 1
            continue
        ref = tc_in.reference
        if ref is not None:
            ref = ref.strip() or None
        tc = EvaluationTestCase(
            task_id=task.id,
            query=q,
            reference=ref,
            source="manual",
        )
        repo.add_test_case(tc)
        imported += 1
    db.commit()
    return TestCaseBatchImportResult(
        task_id=task.id,
        imported=imported,
        skipped=skipped,
    )


def resolve_task(db: Session, user_id: int, task_id: int) -> EvaluationResolveResponse:
    """
    Get evaluation task detail for user.
    ok=false when missing or forbidden.
    ok=true with full task when present.
    """
    task = EvaluationRepository(db).get_task_for_user(
        task_id, user_id, with_test_cases=True
    )
    if not task:
        return EvaluationResolveResponse(ok=False, task_id=task_id)
    return EvaluationResolveResponse(
        ok=True,
        task_id=task_id,
        task=EvaluationTaskResponse.model_validate(task),
    )


def get_task_detail(db: Session, user_id: int, task_id: int) -> EvaluationTask:
    """Get task detail including test cases"""
    task = EvaluationRepository(db).get_task_for_user(
        task_id, user_id, with_test_cases=True
    )
    if not task:
        raise ResourceNotFoundError("Evaluation task not found")
    return task


def delete_task(db: Session, user_id: int, task_id: int, force: bool) -> dict:
    """Delete task (cascade cases and results)"""
    repo = EvaluationRepository(db)
    task = repo.get_task_for_user(task_id, user_id, with_test_cases=False)
    if not task:
        raise ResourceNotFoundError("Evaluation task not found")
    if task.status == "running" and not force:
        raise BadRequestError(
            "Task is running; use force=true to terminate and delete"
        )
    repo.delete_task(task)
    db.commit()
    return {"message": "Deleted successfully", "task_id": task_id}


def schedule_run(
    db: Session,
    user_id: int,
    task_id: int,
    background_tasks: BackgroundTasks,
    force: bool = False,
) -> dict:
    """
    Schedule evaluation run
    """
    repo = EvaluationRepository(db)
    task = repo.get_task_for_user(task_id, user_id, with_test_cases=False)
    if not task:
        raise ResourceNotFoundError("Evaluation task not found")

    if task.status == "running":
        if force:
            task.status = "pending"  # type: ignore
            task.error_message = None  # type: ignore
            db.commit()
            db.refresh(task)
        elif _is_stale_running(task):
            task.status = "failed"  # type: ignore
            task.error_message = (  # type: ignore
                "Previous run may have been interrupted; status reset — you can run again"
            )
            db.commit()
            db.refresh(task)
        else:
            raise BadRequestError(
                "Task is running. Use force=true to re-run after restart or no progress"
            )

    # Set running before enqueue so GET matches POST /run immediately;
    # Avoid frontend optimistic update overwritten by stale pending fetch.
    task.status = "running"  # type: ignore
    task.error_message = None  # type: ignore
    db.commit()
    db.refresh(task)

    background_tasks.add_task(run_evaluation_task, task_id)
    return {"message": "Evaluation started", "task_id": task_id}


def list_results(db: Session, user_id: int, task_id: int):
    """List evaluation results for user"""
    repo = EvaluationRepository(db)
    task = repo.get_task_for_user(task_id, user_id, with_test_cases=False)
    if not task:
        raise ResourceNotFoundError("Evaluation task not found")
    return repo.list_results_for_task_ordered(task_id)
