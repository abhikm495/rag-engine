# Backend project architecture

This describes layering and dependency direction under `backend/app`, consistent with official practices for [FastAPI](https://fastapi.tiangolo.com/), [SQLAlchemy 2.0](https://docs.sqlalchemy.org/en/20/), and [LangChain](https://python.langchain.com/docs/).

## Entry and lifecycle

- **Entry**: `app/main.py` creates the `FastAPI` app, registers `CORSMiddleware`, mounts `api_router`, and implements **`lifespan`** ([FastAPI Advanced — Events](https://fastapi.tiangolo.com/advanced/events/)): on startup, initialize MinIO and run Alembic migrations.
- **CORS**: `allow_origins=["*"]` with **`allow_credentials=False`** (wildcard origins plus credentials can cause browser/middleware issues; JWT uses the `Authorization` header).
- **Root `GET /`**: When `Accept` includes `text/html` and not `application/json`, **307 redirect to `/docs`** for browsers; scripts or `curl` without HTML still get JSON welcome payload.
- **Service exceptions**: Global handler for `AppServiceError` maps via `app/api/errors.py` `http_exception_from_service` to JSON shaped like `HTTPException` (`detail`), including status codes and `WWW-Authenticate` on 401.
- **Health check**: `GET /api/health` returns `status` and `version` (`app.core.config.settings.VERSION`) for orchestration and probes.

## Layer structure

```
app/
├── main.py                 # App factory, lifespan, CORS, AppServiceError handler, root + /api/health
├── api/                    # HTTP: dependency injection, error mapping, v1 router aggregation
│   └── api_v1/api.py       # Mount module routers under /api
├── core/                   # Cross-cutting: config, security, minio, exceptions
├── db/                     # Engine, SessionLocal
├── models/                 # SQLAlchemy ORM models
├── schemas/                # Pydantic v2 request/response models
├── modules/                # Business domains
│   ├── auth/
│   ├── knowledge/          # Knowledge base, documents, retrieval, processing
│   ├── chat/               # Chat, streaming RAG (rag/ subpackage: orchestration & retrieval steps)
│   ├── evaluation/         # RAGAS and related evaluation
│   └── llm_config/         # Per-user LLM/embedding CRUD
├── shared/                 # Shared: vector store factory, Embedding/LLM factories, dedup, etc.
└── startup/                # Startup migration wrapper
```

## Dependency direction (convention)

1. **`routes`** only parse requests, call **service**, return `schemas` or streaming responses.
2. **`service`** orchestrates business logic: **repository**, **models**, and **shared** factories/vector operations.
3. **`repository`** encapsulates Session queries and persistence; avoid complex SQL in routes.
4. **`shared`** does not depend on specific business modules—only on `core.config`, `schemas.ai_runtime`, and similar config types.

This makes it easier to swap DB or vector backends in unit tests.

## Configuration

- **Infrastructure**: `app/core/config.py` uses [pydantic-settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) from env and root `.env` for MySQL, JWT, MinIO, Chroma, etc.
- **Model runtime**: Chat and embedding API keys, base URLs, model names, etc. are stored in “Model configuration” in the DB, loaded via `load_ai_runtime_for_user` as `AiRuntimeSettings` (`app/shared/ai_runtime_loader.py`), used with JWT user context.

## RAG implementation notes

- Retrieval and generation use **LangChain 1.x LCEL** instead of removed APIs like `create_retrieval_chain`; see [LangChain docs](https://python.langchain.com/docs/).
- **Chat retrieval pipeline**: `modules/chat/rag_service.py` loads vector collections then calls `RagOrchestrator` in `modules/chat/rag/orchestrator.py`; step implementations in `rag/modules_impl.py`; dense/BM25/RRF in `rag/retrieval_core.py`; options in `schemas/rag_pipeline.py` (from `rag_options` on `POST /api/chat/{id}/messages`).
- Vector storage via `shared/vector_store` factory; MVP primarily **Chroma** ([langchain-chroma](https://python.langchain.com/docs/integrations/vectorstores/chroma/)).
- Document parsing and chunking in `modules/knowledge/document_processor.py`; long synchronous work should use `asyncio.to_thread` to avoid blocking the event loop (noted in code).
- **Evaluation retrieval**: `modules/evaluation/evaluation_service.py` reuses `retrieve_for_context` (pure vector merge, same as default Native chat path).

## Data and migrations

- Schema defined in `app/models`; versions managed by **Alembic** ([docs](https://alembic.sqlalchemy.org/en/latest/)); scripts under `alembic/versions`.

## Extension points

- **New vector store**: Implement abstraction in `shared/vector_store` and register in the factory.
- **New LLM provider**: Extend `LLMFactory` / `EmbeddingsFactory` per LangChain integrations, keeping fields aligned with `AiRuntimeSettings`.