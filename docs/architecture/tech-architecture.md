# Technical architecture

## Cross-cutting capabilities

- **Global `AppServiceError` handling**: `app/main.py` registers an exception handler that maps predictable service-layer errors to JSON (`detail`); see `app/api/errors.py`.
- **Root path and docs**: `GET /` redirects browser HTML requests to `/docs`; OpenAPI JSON is at `/api/openapi.json` (aligned with `API_V1_STR`).

## System architecture diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                         FastAPI application                        │
├─────────────────────────────────────────────────────────────────┤
│  Routes (HTTP)                                                   │
│  ├── /api/auth          Authentication                            │
│  ├── /api/knowledge-base  Knowledge base + documents             │
│  ├── /api/chat          Chat + streaming RAG (SSE)               │
│  ├── /api/evaluation    RAG evaluation                           │
│  └── /api/llm-configs   LLM/embedding configuration              │
├─────────────────────────────────────────────────────────────────┤
│  Service (business logic)                                        │
│  ├── AuthService        Register / login / JWT                   │
│  ├── KnowledgeBaseService / DocumentService  KB & document mgmt  │
│  ├── rag_service + RagOrchestrator  Modular retrieval + LCEL     │
│  ├── EvaluationService  RAGAS evaluation                         │
│  └── LLMConfigService   Configuration management                 │
├─────────────────────────────────────────────────────────────────┤
│  Repository (data access)                                        │
│  └── SQLAlchemy ORM + Alembic migrations                         │
├─────────────────────────────────────────────────────────────────┤
│  AI Runtime                                                      │
│  ├── LLMFactory        OpenAI / Ollama LLM                       │
│  ├── EmbeddingsFactory OpenAI / Ollama embeddings                │
│  └── VectorStoreFactory ChromaDB                                 │
└─────────────────────────────────────────────────────────────────┘
         │                  │                  │
         ▼                  ▼                  ▼
     ┌──────┐          ┌──────────┐       ┌─────────┐
     │ MySQL │          │  MinIO   │       │ ChromaDB│
     └──────┘          └──────────┘       └─────────┘
```

## Layered design

```
┌─────────────────────┐
│   Routes (HTTP)     │  ← Accept requests, validate parameters
├─────────────────────┤
│   Service           │  ← Orchestrate business logic
├─────────────────────┤
│   Repository        │  ← Data access abstraction
├─────────────────────┤
│   SQLAlchemy / DB   │  ← Database operations
└─────────────────────┘
```

## Key technical designs

### 1. ContextVar injection

Per-user LLM/embedding configuration is passed through `ContextVar` in async requests and background tasks:

```python
# app/shared/ai_runtime_context.py
ai_runtime_settings_var: ContextVar[AiRuntimeSettings | None] = ContextVar(
    "ai_runtime_settings", default=None
)

# Usage
set_ai_runtime_token(settings)  # set
reset_ai_runtime_token()         # cleanup
```

### 2. ai_runtime_scope

A `contextmanager` wrapper that sets and clears the ContextVar:

```python
# app/shared/ai_runtime_scope.py
@contextmanager
def ai_runtime_scope(settings: AiRuntimeSettings):
    token = set_ai_runtime_token(settings)
    try:
        yield
    finally:
        reset_ai_runtime_token(token)
```

### 3. LCEL pipeline

LangChain Expression Language composes the RAG chain:

```python
chain = prompt | llm | StrOutputParser()
```

### 4. SSE streaming response

```javascript
// Format
data: {"text": "<base64_ctx>__LLM_RESPONSE__<text chunk>"}
```

## External service dependencies

| Service | Purpose | Configuration |
|---------|---------|---------------|
| MySQL | Relational data | `MYSQL_*` env vars |
| MinIO | Document object storage | `MINIO_*` env vars |
| ChromaDB | Vector database | `CHROMA_DB_HOST/PORT` |
| OpenAI/Ollama | LLM + embeddings | User config in DB |