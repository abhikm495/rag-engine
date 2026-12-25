# Data model

## ER diagram

```
┌─────────────┐       ┌─────────────────────┐       ┌─────────────┐
│    User     │───────│ LlmEmbeddingConfig  │       │             │
└─────────────┘       └─────────────────────┘       │
     │                                                  │
     │ 1:N                                           │ 1:N
     ▼                                                │
┌─────────────┐       ┌─────────────────────┐       ┌─────────────┐
│KnowledgeBase│───────│  Document           │───────│DocumentChunk│
└─────────────┘       └─────────────────────┘       └─────────────┘
     │                        │
     │ N:M              1:N   │
     ▼                        ▼
┌─────────────┐       ┌─────────────────────┐
│    Chat     │───────│  ProcessingTask     │
└─────────────┘       └─────────────────────┘
     │
     │ 1:N
     ▼
┌─────────────┐
│   Message   │
└─────────────┘
```

## Entity reference

### User

| Field | Type | Description |
|-------|------|-------------|
| id | int | Primary key |
| username | str | Username |
| email | str | Email |
| hashed_password | str | bcrypt-hashed password |
| active_llm_embedding_config_id | int | Active LLM config |

### KnowledgeBase

| Field | Type | Description |
|-------|------|-------------|
| id | int | Primary key |
| name | str | Knowledge base name |
| description | str | Description |
| user_id | int | Owner FK |

### Document

| Field | Type | Description |
|-------|------|-------------|
| id | int | Primary key |
| knowledge_base_id | int | Knowledge base FK |
| file_name | str | Original filename |
| file_hash | str | SHA256 hash (dedup) |
| minio_object_name | str | MinIO object path |

### DocumentChunk

| Field | Type | Description |
|-------|------|-------------|
| id | str | SHA256 hash as primary key |
| document_id | int | Document FK |
| chunk_index | int | Chunk index |
| content | str | Text content |
| metadata | dict | Metadata |

### Chat

| Field | Type | Description |
|-------|------|-------------|
| id | int | Primary key |
| user_id | int | Owner FK |
| name | str | Chat name |

### Message

| Field | Type | Description |
|-------|------|-------------|
| id | int | Primary key |
| chat_id | int | Chat FK |
| role | str | user / assistant |
| content | str | Message content (includes citation context) |

### LlmEmbeddingConfig

| Field | Type | Description |
|-------|------|-------------|
| id | int | Primary key |
| user_id | int | Owner FK |
| name | str | Config name |
| config_json | dict | AiRuntimeSettings JSON |

### EvaluationTask

| Field | Type | Description |
|-------|------|-------------|
| id | int | Primary key |
| name | str | Task name |
| evaluation_type | str | full / retrieval / generation |

## Core table list

| Table | Description |
|-------|-------------|
| `users` | User accounts |
| `knowledge_bases` | Knowledge base metadata (includes `parent_child_chunking` for parent-child ingestion) |
| `documents` | Processed documents |
| `document_uploads` | Temporary upload records |
| `document_chunks` | Chunk metadata |
| `processing_tasks` | Document processing task status |
| `chats` | Chats |
| `messages` | Messages |
| `chat_knowledge_bases` | Chat ↔ knowledge base many-to-many |
| `llm_embedding_configs` | Per-user model configs |
| `evaluation_tasks` | Evaluation tasks |
| `evaluation_test_cases` | Test cases |
| `evaluation_results` | Evaluation results |