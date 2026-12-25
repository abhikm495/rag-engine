# Backend Model and Schema design summary

This document summarizes responsibilities of **SQLAlchemy models** (`app/models`) and **Pydantic schemas** (`app/schemas`). Table names follow migrations and models.

## ORM models (main tables)

| Table | Model | Description |
|-------|-------|-------------|
| `users` | `User` | Users; `active_llm_embedding_config_id` points to the active model config |
| `llm_embedding_configs` | `LlmEmbeddingConfig` | Per-user LLM/embedding JSON configs |
| `knowledge_bases` | `KnowledgeBase` | Knowledge bases owned by a user |
| `documents` | `Document` | Processed document metadata (MinIO path, hash, etc.) |
| `document_uploads` | `DocumentUpload` | Upload lifecycle records |
| `processing_tasks` | `ProcessingTask` | Document processing task status |
| `document_chunks` | `DocumentChunk` | Chunk-level metadata |
| `chats` | `Chat` | Chat sessions |
| `messages` | `Message` | Individual messages |
| `evaluation_tasks` | `EvaluationTask` | Evaluation tasks |
| `evaluation_test_cases` | `EvaluationTestCase` | Evaluation test cases |
| `evaluation_results` | `EvaluationResult` | Evaluation results |

Common fields such as timestamps are in `app/models/base.py`.

## Pydantic schemas

`app/schemas` is split by domain (e.g. `user.py`, `knowledge.py`, `chat.py`, `evaluation.py`, `llm_embedding_config.py`) for:

- API request validation and response serialization ([Pydantic v2](https://docs.pydantic.dev/latest/));
- OpenAPI doc generation ([FastAPI](https://fastapi.tiangolo.com/tutorial/body/)).

**Runtime AI configuration** uses `AiRuntimeSettings` in `schemas/ai_runtime.py`, aligned with database `config_json`, for factory-created LangChain models.

## Relationship to migrations

Physical schema is defined by **Alembic** migrations ([docs](https://alembic.sqlalchemy.org/en/latest/)). After model changes, generate a new migration to keep environments in sync.