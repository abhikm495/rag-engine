"""
Embedding factory
=================
``EMBEDDINGS_PROVIDER`` supports two values:

- ``openai`` — ``OpenAIEmbeddings`` + embedding fields from user runtime config (ContextVar)
- ``ollama`` — ``OllamaEmbeddings``

Alias: ``open_ai`` → ``openai``. tiktoken and ``check_embedding_ctx_length`` disabled for gateway compatibility.
"""

from __future__ import annotations

from typing import Final

from langchain_core.embeddings import Embeddings
from langchain_ollama import OllamaEmbeddings
from langchain_openai import OpenAIEmbeddings

from app.shared.ai_runtime_context import get_ai_runtime


def _openai_base(url: str) -> str:
    b = (url or "").strip()
    return b if not b or b.endswith("/") else f"{b}/"


def _ollama_host(url: str) -> str:
    return (url or "").strip().rstrip("/")


_PROVIDER_ALIASES: Final[dict[str, str]] = {
    "open_ai": "openai",
}

_SUPPORTED: Final[frozenset[str]] = frozenset({"ollama", "openai"})


def _canonical_provider(raw: str) -> str:
    key = (raw or "").strip().lower().replace("-", "_")
    return _PROVIDER_ALIASES.get(key, key)


def _openai_embeddings_base_url() -> str:
    s = get_ai_runtime()
    custom = (s.openai_embeddings_api_base or "").strip()
    return custom if custom else s.openai_api_base


def _openai_embeddings_api_key() -> str:
    s = get_ai_runtime()
    custom = (s.openai_embeddings_api_key or "").strip()
    return custom if custom else s.openai_api_key


def _ollama_embeddings_base_url() -> str:
    s = get_ai_runtime()
    custom = (s.ollama_embeddings_api_base or "").strip()
    return custom if custom else s.ollama_api_base


def _openai_style_embeddings(*, api_key: str, base_url: str, model: str) -> Embeddings:
    return OpenAIEmbeddings(
        api_key=api_key,
        base_url=_openai_base(base_url),
        model=model,
        tiktoken_enabled=False,
        check_embedding_ctx_length=False,
    )


class EmbeddingsFactory:
    """Create text embedding models from injected runtime settings."""

    @staticmethod
    def create() -> Embeddings:
        s = get_ai_runtime()
        provider = _canonical_provider(s.embeddings_provider)

        if provider not in _SUPPORTED:
            raise ValueError(
                f"Unsupported embeddings_provider={s.embeddings_provider!r} "
                f"(resolved to {provider!r}). Use openai or ollama; "
                "for other OpenAI-compatible gateways set openai and configure base URL and API key."
            )

        if provider == "openai":
            return _openai_style_embeddings(
                api_key=_openai_embeddings_api_key(),
                base_url=_openai_embeddings_base_url(),
                model=s.openai_embeddings_model,
            )

        return OllamaEmbeddings(
            model=s.ollama_embeddings_model,
            base_url=_ollama_host(_ollama_embeddings_base_url()),
        )