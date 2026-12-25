"""
RAG evaluation models
"""

from sqlalchemy import Column, Integer, String, ForeignKey, Text, DateTime, JSON, Float
from sqlalchemy.orm import relationship
from app.models.base import Base, TimestampMixin


class EvaluationTask(Base, TimestampMixin):
    """RAG evaluation task."""
    __tablename__ = "evaluation_tasks"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)

    # Scope
    knowledge_base_id = Column(Integer, ForeignKey("knowledge_bases.id"), nullable=True)

    # Config
    top_k = Column(Integer, default=5)
    evaluation_type = Column(String(50), default="full")  # retrieval / generation / full
    # Optional JSON list of metric names; empty uses defaults for evaluation_type
    evaluation_metrics = Column(JSON, nullable=True)
    # Optional RAGAS judge overrides (merged with model settings; no API keys)
    judge_config = Column(JSON, nullable=True)

    # Status
    status = Column(String(20), default="pending")  # pending / running / completed / failed
    error_message = Column(Text, nullable=True)

    # Aggregated results
    summary = Column(JSON, nullable=True)

    # Judge LLM provider label
    llm_provider = Column(String(50), nullable=True)

    created_by = Column(Integer, ForeignKey("users.id"))
    user = relationship("User")

    test_cases = relationship(
        "EvaluationTestCase",
        back_populates="task",
        cascade="all, delete-orphan"
    )
    results = relationship(
        "EvaluationResult",
        back_populates="task",
        cascade="all, delete-orphan"
    )


class EvaluationTestCase(Base, TimestampMixin):
    """Single evaluation test case."""
    __tablename__ = "evaluation_test_cases"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("evaluation_tasks.id"), nullable=False)

    query = Column(Text, nullable=False)

    reference = Column(Text, nullable=True)

    source = Column(String(50), default="manual")  # manual / auto_generated
    auto_generated = Column(Integer, default=0)

    task = relationship("EvaluationTask", back_populates="test_cases")
    results = relationship("EvaluationResult", back_populates="test_case")


class EvaluationResult(Base, TimestampMixin):
    """Evaluation result for one test case."""
    __tablename__ = "evaluation_results"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("evaluation_tasks.id"), nullable=False)
    test_case_id = Column(Integer, ForeignKey("evaluation_test_cases.id"), nullable=True)

    retrieved_contexts = Column(JSON, nullable=True)

    generated_answer = Column(Text, nullable=True)

    context_relevance = Column(Float, nullable=True)
    faithfulness = Column(Float, nullable=True)
    answer_relevance = Column(Float, nullable=True)
    context_recall = Column(Float, nullable=True)
    context_precision = Column(Float, nullable=True)
    ragas_score = Column(Float, nullable=True)

    passed = Column(Integer, nullable=True)

    judge_details = Column(JSON, nullable=True)

    task = relationship("EvaluationTask", back_populates="results")
    test_case = relationship("EvaluationTestCase", back_populates="results")