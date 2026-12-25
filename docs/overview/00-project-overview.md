# Project overview

## Introduction

RAG Engine is a **RAG (Retrieval-Augmented Generation) engine** backend built on FastAPI, providing knowledge base management, intelligent chat, and RAG evaluation.

## Core capabilities

| Capability | Description |
|------------|-------------|
| **Knowledge base management** | Multiple knowledge bases; document upload, parsing, chunking, and vector storage |
| **Intelligent chat** | Streaming RAG chat over knowledge bases with multi-KB linking; configurable retrieval pipeline (hybrid search, rerank, citation detail pages, etc.) |
| **RAG evaluation** | Automated evaluation with the RAGAS metric suite |
| **Flexible configuration** | OpenAI / Ollama multi-model configuration management |

## Technology stack

| Layer | Technology |
|-------|------------|
| Framework | FastAPI + SQLAlchemy + Alembic |
| Relational database | MySQL |
| Vector database | ChromaDB |
| Object storage | MinIO |
| AI integration | OpenAI / Ollama (LLM + Embeddings) |
| RAG framework | LangChain (LCEL) |
| Evaluation framework | RAGAS (Strict JSON) |

## Planning and TODOs

Repository-level **TODOs** and **future optimization directions** are in the root [README.md](../../README.md). Suggested landing order is also in [Development roadmap (suggested)](./01-development-roadmap.md).

## Documentation index

### Architecture

- [Technical architecture](../architecture/tech-architecture.md)
- [Data model](../architecture/data-models.md)
- [API routes](../architecture/api-routes.md)

### Business flows

- [Business flow overview](../workflows/00-workflows-index.md)
- [Authentication module](../workflows/01-auth.md)
- [Knowledge base module](../workflows/02-knowledge-base.md)
- [Chat module](../workflows/03-chat.md)
- [Evaluation module](../workflows/04-evaluation.md)
- [LLM configuration module](../workflows/05-llm-config.md)

## Scope boundaries

- **Backend**: Python 3.11, FastAPI + SQLAlchemy + Alembic + MySQL; MinIO for objects; Chroma as the primary vector store.
- **Frontend**: Next.js 14 + React 18 + TypeScript + Tailwind (see repository code for actual pages).
- **Models**: Not tied to a single cloud vendor; per-user config supports OpenAI-compatible APIs and Ollama, etc. (see `LLMFactory` / `EmbeddingsFactory`).

## Official documentation

| Component | Documentation |
|-----------|---------------|
| FastAPI | <https://fastapi.tiangolo.com/> |
| Pydantic v2 | <https://docs.pydantic.dev/latest/> |
| SQLAlchemy 2 | <https://docs.sqlalchemy.org/en/20/> |
| LangChain | <https://python.langchain.com/docs/> |
| Chroma | <https://docs.trychroma.com/> |
| RAGAS | <https://docs.ragas.io/> |