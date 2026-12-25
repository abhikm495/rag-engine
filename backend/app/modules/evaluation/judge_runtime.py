"""
RAGAS judge runtime: merge per-task judge_config with global AiRuntimeSettings.
Task may override API keys; unset keys fall back to global model settings.
"""

from __future__ import annotations

from typing import Union

from app.schemas.ai_runtime import AiRuntimeSettings
from app.schemas.evaluation import EvaluationJudgeConfig


def merge_ai_runtime_for_judge(
    base: AiRuntimeSettings,
    judge: Union[EvaluationJudgeConfig, dict, None],
) -> AiRuntimeSettings:
    if judge is None:
        return base
    if isinstance(judge, dict):
        if not judge:
            return base
        judge = EvaluationJudgeConfig.model_validate(judge)
    raw = judge.model_dump(exclude_none=True)
    patch = {k: v for k, v in raw.items() if v != ""}
    if not patch:
        return base
    merged = {**base.model_dump(), **patch}
    return AiRuntimeSettings.model_validate(merged)