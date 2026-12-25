"""
Evaluation task data access
===========================
EvaluationTask queries including accessible-by-user rules and KnowledgeBase outer join.
"""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session, joinedload

from app.models.evaluation import EvaluationResult, EvaluationTask, EvaluationTestCase
from app.models.knowledge import KnowledgeBase


def evaluation_task_accessible(user_id: int) -> Any:
    """
    SQL filter for tasks visible to user:
    - created_by is user; or
    - legacy rows with null created_by and KB owned by user.
    """
    return or_(
        EvaluationTask.created_by == user_id,
        and_(
            EvaluationTask.created_by.is_(None),
            EvaluationTask.knowledge_base_id.isnot(None),
            KnowledgeBase.id == EvaluationTask.knowledge_base_id,
            KnowledgeBase.user_id == user_id,
        ),
    )


class EvaluationRepository:
    """Evaluation task repository."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def _base_task_query(self, user_id: int):
        return (
            self.db.query(EvaluationTask)
            .outerjoin(
                KnowledgeBase,
                KnowledgeBase.id == EvaluationTask.knowledge_base_id,
            )
            .filter(evaluation_task_accessible(user_id))
        )

    def get_owned_kb(self, kb_id: int, user_id: int) -> Optional[KnowledgeBase]:
        """Validate KB ownership when creating a task."""
        return (
            self.db.query(KnowledgeBase)
            .filter(
                KnowledgeBase.id == kb_id,
                KnowledgeBase.user_id == user_id,
            )
            .first()
        )

    def add_task(self, task: EvaluationTask) -> None:
        self.db.add(task)

    def add_test_case(self, tc: EvaluationTestCase) -> None:
        self.db.add(tc)

    def list_tasks(
        self, user_id: int, skip: int = 0, limit: int = 100
    ) -> list[EvaluationTask]:
        return (
            self._base_task_query(user_id)
            .order_by(EvaluationTask.id.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

    def get_task_for_user(
        self, task_id: int, user_id: int, *, with_test_cases: bool = False
    ) -> Optional[EvaluationTask]:
        q = self._base_task_query(user_id).filter(EvaluationTask.id == task_id)
        if with_test_cases:
            q = q.options(joinedload(EvaluationTask.test_cases))
        return q.first()

    def delete_task(self, task: EvaluationTask) -> None:
        self.db.delete(task)

    def list_results_for_task_ordered(self, task_id: int) -> list[EvaluationResult]:
        return (
            self.db.query(EvaluationResult)
            .filter(EvaluationResult.task_id == task_id)
            .order_by(EvaluationResult.id)
            .all()
        )