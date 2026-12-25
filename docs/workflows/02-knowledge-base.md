# Knowledge base module

## Table of contents

- [Overview](#overview)
- [API endpoints](#api-endpoints)
- [Document processing flow](#document-processing-flow)
- [Incremental update](#incremental-update)
- [Key code](#key-code)

## Overview

The knowledge base module handles document upload, parsing, chunking, vector storage, and retrieval testing.

**Source**: `app/modules/knowledge/`

## API endpoints

### Knowledge base CRUD

| Method | Endpoint | Function |
|--------|----------|----------|
| POST | `/api/knowledge-base` | Create knowledge base |
| GET | `/api/knowledge-base` | List knowledge bases |
| GET | `/api/knowledge-base/{kb_id}` | Knowledge base detail |
| PUT | `/api/knowledge-base/{kb_id}` | Update metadata |
| DELETE | `/api/knowledge-base/{kb_id}` | Delete knowledge base |

### Documents and retrieval

| Method | Endpoint | Function |
|--------|----------|----------|
| POST | `/api/knowledge-base/{kb_id}/documents/upload` | Multi-file upload |
| POST | `/api/knowledge-base/{kb_id}/documents/preview` | Preview chunks |
| POST | `/api/knowledge-base/{kb_id}/documents/process` | Submit parse and vectorize tasks |
| POST | `/api/knowledge-base/cleanup` | Clean temp uploads (no time threshold; rules in [api-routes.md](../architecture/api-routes.md)) |
| GET | `/api/knowledge-base/{kb_id}/documents/tasks` | Processing task status (`task_ids` query param) |
| POST | `/api/knowledge-base/{kb_id}/documents/{doc_id}/replace` | Same-name re-upload (`multipart` field `file`); optional Query `chunk_size`, `chunk_overlap` (default 1000 / 200; overlap must be less than chunk size); overwrites MinIO and calls `process_document` for incremental vectors |
| GET | `/api/knowledge-base/{kb_id}/documents/{doc_id}` | Document detail |
| DELETE | `/api/knowledge-base/{kb_id}/documents/{doc_id}` | Delete document |
| POST | `/api/knowledge-base/{kb_id}/documents/batch-delete` | Batch delete documents |
| GET | `/api/knowledge-base/{kb_id}/chunks/{chunk_id}` | Single chunk detail (chat citation navigation; ownership check) |
| POST | `/api/knowledge-base/test-retrieval` | Retrieval test (body: `kb_id`, `query`, etc.) |

### Parent-child chunk ingestion (optional)

- **Recommended**: On **create/edit knowledge base** in the frontend, enable “Parent-child chunk ingestion”, mapping to `knowledge_bases.parent_child_chunking` (`app/models/knowledge.py`). New process/replace ingest for that KB uses large parent chunks and smaller child chunks: parent rows in `document_chunks` only; **only children** are written to Chroma; child metadata includes `parent_chunk_id`. Preview uses the same strategy.
- **Fallback**: Env **`RAG_PARENT_CHILD_INGEST=true`** (`app/core/config.py`) enables parent-child ingestion for **any** KB when the per-KB flag is off (ops-wide toggle). Combined with per-KB: `use = kb.parent_child_chunking or RAG_PARENT_CHILD_INGEST`.
- **Chat side**: Whether parent blocks are expanded after retrieval is controlled by `rag_options.parent_child` (`RagPipelineOptions`), independent of ingestion flags.

## Document processing flow

```
┌─────────────────────────────────────────────────────────────────┐
│  1. Upload                                                       │
│     User uploads → MinIO staging → DocumentUpload record         │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  2. Background processing (process_document_background)          │
│     asyncio.to_thread to avoid blocking the event loop           │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  3. Parse                                                        │
│     Loader by extension:                                         │
│     - PyPDFLoader (.pdf)                                         │
│     - Docx2txtLoader (.docx)                                     │
│     - UnstructuredMarkdownLoader (.md)                           │
│     - TextLoader (.txt)                                          │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  4. Chunk                                                        │
│     RecursiveCharacterTextSplitter                               │
│     - chunk_size: 1000 (default; replace/preview can override)   │
│     - chunk_overlap: 200 (default; must be < chunk_size)         │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  5. Vectorize                                                    │
│     EmbeddingsFactory.create() → Chroma                          │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  6. Complete                                                     │
│     Move to permanent storage → Document + DocumentChunk records │
└─────────────────────────────────────────────────────────────────┘
```

## Incremental update

### Two paths

| Scenario | Entry | Implementation |
|----------|-------|----------------|
| First ingest of new file | `POST …/documents/process` → `process_document_background` → `_process_document_background_sync` | **Full**: new `Document`, all chunks and vectors |
| Replace file for ingested doc | `POST …/documents/{doc_id}/replace` (optional Query chunk params) | Overwrite MinIO then **`process_document`**: compare chunk hashes to `ChunkRecord` (`app/shared/chunk_record.py`), add/remove changed chunks and recompute vectors; chunk size/overlap via Query, same as `process_document` |

Chunk IDs match the full path: `sha256(f"{kb_id}:{file_name}:{chunk body}")` (see `document_processor.py`).

### File dedup (first upload)

In `upload_kb_documents`, lookup existing `Document` in the same KB by `file_name + file_hash`; if found, return `skip_processing` without a new task.

## Key code

- `document_processor.py`: `preview_document`, `process_document` (incremental), `_process_document_background_sync` (full), `process_document_background`
- `document_service.py`: `upload_kb_documents`, `replace_kb_document`, `cleanup_temp_files`
- `retrieval_service.py`: `kb_similarity_search`