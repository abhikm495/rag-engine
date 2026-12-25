"""
LLM factory
===========
Create chat models from runtime config for RAG chat and evaluation.

Two providers:
- **openai**: `init_chat_model(..., model_provider="openai")`. Any OpenAI-compatible HTTP API
  (DeepSeek, Zhipu GLM, self-hosted gateway, etc.) uses chat_provider=openai.
- **ollama**: local ``langchain_ollama.ChatOllama``.

Config comes from the database (ContextVar), not .env.
"""

from __future__ import annotations

from typing import Optional

from langchain.chat_models.base import init_chat_model
from langchain_core.language_models import BaseChatModel
from langchain_ollama import ChatOllama

from app.shared.ai_runtime_context import get_ai_runtime

_SUPPORTED = frozenset({"openai", "ollama"})


def _openai_base(url: str) -> str:
    b = (url or "").strip()
    return b if not b or b.endswith("/") else f"{b}/"


def _ollama_host(url: str) -> str:
    return (url or "").strip().rstrip("/")


class LLMFactory:
    """Build LangChain BaseChatModel instances from config."""

    @staticmethod
    def create(
        provider: Optional[str] = None,
        temperature: float = 0,
        streaming: bool = True,
    ) -> BaseChatModel:
        s = get_ai_runtime()
        provider = (provider or s.chat_provider).lower()
        if provider not in _SUPPORTED:
            raise ValueError(
                f"Unsupported chat_provider={provider!r}; supported: {sorted(_SUPPORTED)}."
                " Use chat_provider=openai for DeepSeek / Zhipu etc., with gateway, API key, and model name."
            )

        if provider == "openai":
            return init_chat_model(
                model=s.openai_model,
                model_provider="openai",
                api_key=s.openai_api_key,
                base_url=_openai_base(s.openai_api_base),
                temperature=temperature,
                streaming=streaming,
            )

        return ChatOllama(
            model=s.ollama_model,
            base_url=_ollama_host(s.ollama_api_base),
            temperature=temperature,
        )