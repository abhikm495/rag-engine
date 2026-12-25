"""
RAG evaluation API
==================
Create tasks / import cases → run background retrieval+generation+RAGAS → fetch results.
"""

from typing import Any, List

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import require_active_ai_runtime
from app.core.exceptions import BadRequestError, ResourceNotFoundError
from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.ai_runtime import AiRuntimeSettings
from app.schemas.evaluation import (
    EvaluationResolveResponse,
    EvaluationResultResponse,
    EvaluationTaskCreate,
    EvaluationTaskResponse,
    TestCaseBatchImport,
    TestCaseBatchImportResult,
)
from app.modules.evaluation.evaluation_config import get_evaluation_types_config
from app.modules.evaluation.task_api_service import (
    create_task,
    delete_task,
    get_task_detail,
    import_test_cases,
    list_results,
    list_tasks,
    resolve_task,
    schedule_run,
)

router = APIRouter()


@router.get("/types", response_model=List[dict])
def get_evaluation_types(
    current_user: User = Depends(get_current_user),
) -> Any:
    """Evaluation types and metrics for create-task UI."""
    return get_evaluation_types_config()


@router.post("", response_model=EvaluationTaskResponse)
def create_evaluation_task(
    *,
    db: Session = Depends(get_db),
    task_in: EvaluationTaskCreate,
    current_user: User = Depends(get_current_user),
    _rt: AiRuntimeSettings = Depends(require_active_ai_runtime),
) -> Any:
    """Create evaluation task with initial test cases."""
    try:
        return create_task(db, current_user.id, task_in)
    except ResourceNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.detail) from e


@router.get("", response_model=List[EvaluationTaskResponse])
def list_evaluation_tasks(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    skip: int = 0,
    limit: int = 100,
) -> Any:
    """List evaluation tasks visible to the user."""
    return list_tasks(db, current_user.id, skip=skip, limit=limit)


@router.post("/{task_id}/test-cases/import", response_model=TestCaseBatchImportResult)
def import_evaluation_test_cases(
    task_id: int,
    body: TestCaseBatchImport,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rt: AiRuntimeSettings = Depends(require_active_ai_runtime),
) -> Any:
    """Append test cases to an existing task."""
    try:
        return import_test_cases(db, current_user.id, task_id, body)
    except ResourceNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.detail) from e
    except BadRequestError as e:
        raise HTTPException(status_code=400, detail=e.detail) from e


@router.get("/resolve/{task_id}", response_model=EvaluationResolveResponse)
def resolve_evaluation_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """Poll detail: HTTP 200 with ok=false when missing."""
    return resolve_task(db, current_user.id, task_id)


@router.get("/{task_id}", response_model=EvaluationTaskResponse)
def get_evaluation_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """Single task detail with test cases."""
    try:
        return get_task_detail(db, current_user.id, task_id)
    except ResourceNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.detail) from e


@router.delete("/{task_id}")
def delete_evaluation_task(
    task_id: int,
    force: bool = Query(
        False,
        description="When true, allow deleting a running task (background worker may still write briefly)",
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """Delete task (cascade results and cases)."""
    try:
        return delete_task(db, current_user.id, task_id, force)
    except ResourceNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.detail) from e
    except BadRequestError as e:
        raise HTTPException(status_code=400, detail=e.detail) from e


@router.post("/{task_id}/run")
def run_evaluation(
    task_id: int,
    background_tasks: BackgroundTasks,
    force: bool = Query(
        False,
        description="When true: reset stuck running tasks and re-queue (common after service restart)",
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rt: AiRuntimeSettings = Depends(require_active_ai_runtime),
) -> Any:
    """Enqueue background RAGAS evaluation pipeline."""
    try:
        return schedule_run(db, current_user.id, task_id, background_tasks, force=force)
    except ResourceNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.detail) from e
    except BadRequestError as e:
        raise HTTPException(status_code=400, detail=e.detail) from e


@router.get("/{task_id}/results", response_model=List[EvaluationResultResponse])
def get_evaluation_results(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """Per-case evaluation results for a task."""
    try:
        return list_results(db, current_user.id, task_id)
    except ResourceNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.detail) from e