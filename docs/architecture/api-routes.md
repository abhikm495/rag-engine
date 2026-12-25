# API routes

Business routes under the **`/api`** prefix (`settings.API_V1_STR`, usually `/api`), matching `app/api/api_v1/api.py` and each module’s `routes*.py`. **`GET /`** and **`GET /api/health`** are defined in `app/main.py`.

## Route overview

| Prefix | Tag | Module | Function |
|--------|-----|--------|----------|
| `/api/auth` | auth | `app.modules.auth` | Register, login, validate token |
| `/api/knowledge-base` | knowledge-base | `app.modules.knowledge` | KB CRUD, document upload/process/retrieval helpers |
| `/api/chat` | chat | `app.modules.chat` | Chat CRUD, streaming RAG (SSE) |
| `/api/evaluation` | evaluation | `app.modules.evaluation` | Evaluation tasks, case import, results |
| `/api/llm-configs` | llm-configs | `app.modules.llm_config` | LLM/embedding config list, CRUD, activate |

## Application-level

| Method | Endpoint | Function |
|--------|----------|----------|
| GET | `/` | Browser redirect to `/docs`; non-HTML clients get JSON |
| GET | `/api/health` | Health check (`status`, `version`) |

## Error responses

**`AppServiceError`** from the business layer (`app.core.exceptions`) is caught by the global handler in `app/main.py` and mapped to JSON like **`HTTPException`**: `{"detail": ...}`; 401 may include `WWW-Authenticate` (see `http_exception_from_service` in `app/api/errors.py`).

## Authentication `/api/auth`

| Method | Endpoint | Function |
|--------|----------|----------|
| POST | `/register` | User registration |
| POST | `/token` | OAuth2 password login |
| POST | `/test-token` | Validate current Bearer token; return user info |

## Knowledge base `/api/knowledge-base`

### KB CRUD (`routes_knowledge_base`)

| Method | Endpoint | Function |
|--------|----------|----------|
| POST | `/` | Create knowledge base |
| GET | `/` | List (`skip`/`limit`) |
| GET | `/{kb_id}` | Detail |
| PUT | `/{kb_id}` | Update metadata |
| DELETE | `/{kb_id}` | Delete KB and related data |

### Documents and retrieval (`routes_documents`, same prefix)

| Method | Endpoint | Function |
|--------|----------|----------|
| POST | `/{kb_id}/documents/upload` | Multi-file upload to MinIO staging |
| POST | `/{kb_id}/documents/preview` | Preview chunks |
| POST | `/{kb_id}/documents/process` | Submit parse/vectorize tasks |
| POST | `/cleanup` | Global temp upload cleanup: delete non-protected `DocumentUpload`, orphan `ProcessingTask`; **no** age threshold; **retain** uploads where `DocumentUpload.status=pending` and linked task is still pending/processing (see `repository.list_uploads_eligible_for_cleanup`) |
| GET | `/{kb_id}/documents/tasks` | Processing task status by `task_ids` |
| POST | `/{kb_id}/documents/{doc_id}/replace` | Same-name re-upload: overwrite MinIO and incremental vector update; Query: `chunk_size` (default 1000), `chunk_overlap` (default 200), require `chunk_overlap < chunk_size` |
| GET | `/{kb_id}/documents/{doc_id}` | Document detail |
| DELETE | `/{kb_id}/documents/{doc_id}` | Delete single document |
| POST | `/{kb_id}/documents/batch-delete` | Batch delete documents |
| GET | `/{kb_id}/chunks/{chunk_id}` | Single chunk detail (citation navigation; validates KB ownership) |
| POST | `/test-retrieval` | Console retrieval test (body: `kb_id`, `query`, etc.) |

## Chat `/api/chat`

| Method | Endpoint | Function |
|--------|----------|----------|
| POST | `/` | Create chat |
| GET | `/` | Chat list (`skip`/`limit`) |
| POST | `/batch-delete` | Batch delete chats |
| GET | `/{chat_id}` | Chat detail |
| DELETE | `/{chat_id}` | Delete chat |
| POST | `/{chat_id}/messages` | Send message, **SSE** streaming RAG; body: `messages` (full history, last is user) + optional `rag_options` (`RagPipelineOptions`: top_k, query_rewrite, multi_kb, hybrid, multi_route, rerank, parent_child, etc.; see `app/schemas/rag_pipeline.py`) |

(Message history is maintained by the frontend via existing structures after create/send; there is no standalone GET “messages only” route.)

## Evaluation `/api/evaluation`

| Method | Endpoint | Function |
|--------|----------|----------|
| GET | `/types` | Available evaluation types/metrics |
| POST | `/` | Create evaluation task |
| GET | `/` | Task list |
| GET | `/resolve/{task_id}` | Resolve task ID (e.g. for frontend routes) |
| GET | `/{task_id}` | Task detail |
| DELETE | `/{task_id}` | Delete task |
| POST | `/{task_id}/test-cases/import` | Batch import test cases |
| POST | `/{task_id}/run` | Trigger evaluation |
| GET | `/{task_id}/results` | Evaluation results list |

## LLM configuration `/api/llm-configs`

| Method | Endpoint | Function |
|--------|----------|----------|
| GET | `/` | List all configs and active config ID |
| POST | `/` | Add config |
| PUT | `/{config_id}` | Update config |
| POST | `/{config_id}/activate` | Activate config |
| DELETE | `/{config_id}` | Delete config (204) |

(No separate `GET /{config_id}`: details are included in the list response.)

## OpenAPI

Interactive docs: **`/docs`** (Swagger UI), **`/redoc`**; OpenAPI JSON: `/api/openapi.json` (aligned with `settings.API_V1_STR`).