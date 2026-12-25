"""
RAG evaluation Pydantic models
================================
"""

from typing import Optional, List, Literal
from pydantic import BaseModel, Field

EvaluationType = Literal["full", "retrieval", "generation"]


class EvaluationJudgeConfig(BaseModel):
    """
    Per-task RAGAS judge runtime: merged with user's model settings; only set fields override.
    Optional dedicated API keys; otherwise chat/embedding keys come from global model settings.
    """

    chat_provider: Optional[Literal["openai", "ollama"]] = Field(
        default=None,
        description="Judge chat model: OpenAI-compatible API or Ollama",
    )
    embeddings_provider: Optional[Literal["openai", "ollama"]] = Field(
        default=None,
        description="Judge embeddings (needed for answer_relevance / answer_correctness, etc.)",
    )

    openai_api_base: Optional[str] = None
    openai_api_key: Optional[str] = None
    openai_model: Optional[str] = None
    openai_embeddings_api_base: Optional[str] = None
    openai_embeddings_api_key: Optional[str] = None
    openai_embeddings_model: Optional[str] = None

    ollama_api_base: Optional[str] = None
    ollama_model: Optional[str] = None
    ollama_embeddings_api_base: Optional[str] = None
    ollama_embeddings_model: Optional[str] = None


class TestCaseCreate(BaseModel):
    """Create evaluation test case."""

    query: str
    reference: Optional[str] = None


class TestCaseBatchImport(BaseModel):
    """Batch import test cases from JSON (same shape as create task)."""

    test_cases: List[TestCaseCreate] = Field(
        ...,
        min_length=1,
        description="At least one row; empty queries are skipped server-side",
    )


class TestCaseBatchImportResult(BaseModel):
    """Batch import result."""

    task_id: int
    imported: int
    skipped: int


class TestCaseResponse(BaseModel):
    """Test case response."""

    id: int
    query: str
    reference: Optional[str] = None

    class Config:
        from_attributes = True


class EvaluationTaskCreate(BaseModel):
    """Create evaluation task."""

    name: str
    description: Optional[str] = None
    knowledge_base_id: Optional[int] = None
    top_k: int = 5
    evaluation_type: EvaluationType = Field(
        default="full",
        description="full=full pipeline | retrieval=retrieval only | generation=generation only",
    )
    evaluation_metrics: Optional[List[str]] = Field(
        default=None,
        description="Optional metric names; default set per evaluation_type",
    )
    judge_config: Optional[EvaluationJudgeConfig] = Field(
        default=None,
        description="Optional RAGAS judge overrides (merged with global model config)",
    )
    test_cases: List[TestCaseCreate]


class EvaluationTaskResponse(BaseModel):
    """Evaluation task response."""

    id: int
    name: str
    description: Optional[str]
    knowledge_base_id: Optional[int]
    top_k: int
    evaluation_type: str
    evaluation_metrics: Optional[List[str]] = None
    judge_config: Optional[dict] = None
    status: str
    error_message: Optional[str]
    summary: Optional[dict]
    test_cases: Optional[List["TestCaseResponse"]] = None

    class Config:
        from_attributes = True


class EvaluationResolveResponse(BaseModel):
    """
    GET /evaluation/resolve/{id}: HTTP 200 with ok=false when missing (avoids log noise).
    When present, ok=true and full task (same as GET /evaluation/{id}).
    """

    ok: bool
    task_id: int
    task: Optional[EvaluationTaskResponse] = None


class EvaluationResultResponse(BaseModel):
    """Single evaluation result."""

    id: int
    task_id: int
    test_case_id: Optional[int]
    retrieved_contexts: Optional[list]
    generated_answer: Optional[str]
    context_relevance: Optional[float]
    faithfulness: Optional[float]
    answer_relevance: Optional[float]
    context_recall: Optional[float]
    context_precision: Optional[float]
    ragas_score: Optional[float]
    passed: Optional[int]
    judge_details: Optional[dict]

    class Config:
        from_attributes = True