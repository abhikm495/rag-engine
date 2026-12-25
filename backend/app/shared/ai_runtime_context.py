"""LLM/embedding runtime settings injected per request or background task (ContextVar)."""

from __future__ import annotations

from contextvars import ContextVar
from typing import Optional

from app.schemas.ai_runtime import AiRuntimeSettings

_ai_runtime_var: ContextVar[Optional[AiRuntimeSettings]] = ContextVar(
    "_ai_runtime_var", default=None
)


# ContextVar: isolated value per request/task
def get_ai_runtime() -> AiRuntimeSettings:
    v = _ai_runtime_var.get()
    if v is None:
        raise RuntimeError("AI runtime settings were not injected")
    return v


def set_ai_runtime_token(s: AiRuntimeSettings):
    return _ai_runtime_var.set(s)


def reset_ai_runtime_token(token) -> None:
    _ai_runtime_var.reset(token)