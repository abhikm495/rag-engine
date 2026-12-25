# Chat module

## Table of contents

- [Overview](#overview)
- [API endpoints](#api-endpoints)
- [Send message request body](#send-message-request-body)
- [RAG flow](#rag-flow)
- [Modular retrieval pipeline](#modular-retrieval-pipeline)
- [SSE streaming](#sse-streaming)
- [Key code locations](#key-code-locations)

## Overview

The chat module provides **streaming RAG** over knowledge bases: multi-KB linking, configurable retrieval pipeline (Native vector search by default), and citations with `[citation:N]` plus chunk detail navigation.

**Source**: `app/modules/chat/` (generation: `rag_service.py`; orchestration: `rag/orchestrator.py`)

## API endpoints

### Chat CRUD

| Method | Endpoint | Function |
|--------|----------|----------|
| POST | `/api/chat` | Create chat |
| GET | `/api/chat` | Chat list |
| POST | `/api/chat/batch-delete` | Batch delete chats |
| GET | `/api/chat/{chat_id}` | Chat detail |
| DELETE | `/api/chat/{chat_id}` | Delete chat |

### Messages and RAG

| Method | Endpoint | Function |
|--------|----------|----------|
| POST | `/api/chat/{chat_id}/messages` | Send message (**SSE** streaming RAG) |

Messages are returned with chat detail and persisted; there is no standalone GET “messages only” route.

## Send message request body

Schema: `app/schemas/chat.py` → `StreamMessagesRequest`.

| Field | Type | Description |
|-------|------|-------------|
| `messages` | `ChatMessageItem[]` | **Full history**; last item must be `role=user` |
| `rag_options` | `RagPipelineOptions \| null` | Optional; omit for backend defaults (below) |

`RagPipelineOptions` is defined in `app/schemas/rag_pipeline.py`:

- **`top_k`** (default `4`, range 1–100): final chunk count in context and citations.
- **Boolean flags** (default `false`): `query_rewrite`, `multi_kb`, `hybrid`, `multi_route`, `rerank`, `parent_child`.
- **Optional numbers**: `rerank_top_n`, `hybrid_vector_weight` (vector weight for hybrid RRF).

**Default behavior (no `rag_options`)**: **Native RAG**—single dense vector search with the user’s raw query (first linked KB that has documents and Chroma), `top_k=4`, no query rewrite, multi-KB, hybrid, multi-route, rerank, or parent-child expansion.

## RAG flow

```
┌─────────────────────────────────────────────────────────────────┐
│  1. Persist messages                                             │
│     Save user message + assistant placeholder (content filled later)│
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  2. Prepare vector collections                                   │
│     For each linked KB: Chroma client only if Documents exist      │
│     Collection name: kb_{id}; aligned with document_chunks / ids    │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  3. Modular retrieval (RagOrchestrator)                            │
│     See next section; results in RagContext.retrieved_docs        │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  4. QA prompt + streaming generation                             │
│     LCEL: qa_prompt | llm | StrOutputParser(); [citation:N] required │
│     User question uses raw query; context from retrieved chunks   │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  5. SSE delivery                                                 │
│     First packet/segment: Base64(JSON{context:[{page_content,metadata}]}) │
│     + separator __LLM_RESPONSE__ + optional first text chunk      │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  6. Write assistant message content (Base64 prefix + body)        │
└─────────────────────────────────────────────────────────────────┘
```

## Modular retrieval pipeline

Executor: `app/modules/chat/rag/orchestrator.py` → `RagOrchestrator.run_retrieval_pipeline`.

Order aligns with [LangChain RAG tutorial](https://python.langchain.com/docs/tutorials/rag/) pre-retrieval / retrieval / post-retrieval:

| Order | Step | Flag | Description |
|-------|------|------|-------------|
| 1 | Query rewrite | `query_rewrite` | History-aware rewrite to standalone retrieval query (LCEL + LLM) |
| 2 | Multi-route recall | `multi_route` | LLM sub-queries, merge and dedupe |
| 3 | Dense + optional hybrid | `hybrid`, `multi_kb` | `retrieve_for_context` (`rag/retrieval_core.py`): vector; with `hybrid`, MySQL BM25 + RRF |
| 4 | Parent-child expansion | `parent_child` | If metadata has `parent_chunk_id`, replace child body with parent full text |
| 5 | Rerank and truncate | `rerank` | FlashRank (optional); truncate to `top_k` |

**Dependencies**: hybrid needs `rank-bm25`; rerank needs `flashrank` (root `backend/requirements.txt`).

**Parent-child ingestion**: Enable via KB **`parent_child_chunking`** (frontend create/edit) or env **`RAG_PARENT_CHILD_INGEST`**; chat must also set `parent_child` to expand parents after retrieval.

## SSE streaming

### Response format

```text
data: {"text": "<base64_json_context>__LLM_RESPONSE__<optional first body>"}
data: {"text": "<subsequent body chunks>"}
...
data: [DONE]
```

After Base64 decode: UTF-8 JSON `{"context":[{"page_content":"...","metadata":{...}}, ...]}`. `metadata` includes `kb_id`, `chunk_id`, `document_id`, `source`, etc. for frontend “citation detail” (`GET /api/knowledge-base/{kb_id}/chunks/{chunk_id}`).

### Frontend parsing

1. Read `data:` lines per SSE spec; parse JSON `text`.
2. If `__LLM_RESPONSE__` is present, first part is citation Base64, second is model text.
3. See `lib/rag-context.ts`, `lib/chat-stream.ts`, `hooks/useChatSession.ts`.

## Key code locations

| Responsibility | Path |
|----------------|------|
| SSE route, inject `rag_options` | `app/modules/chat/routes.py` |
| Streaming entry | `app/modules/chat/rag_service.py` → `generate_response` |
| Pipeline orchestration | `app/modules/chat/rag/orchestrator.py` |
| Context and options | `app/modules/chat/rag/context.py`, `app/schemas/rag_pipeline.py` |
| Step implementations | `app/modules/chat/rag/modules_impl.py` |
| Vector / BM25 / RRF | `app/modules/chat/rag/retrieval_core.py` |
| Pre-stream validation | `app/modules/chat/conversation_service.py` → `get_stream_context` |

**Evaluation alignment**: `app/modules/evaluation/evaluation_service.py` uses `retrieve_for_context` (pure vector, same as default Native chat); evaluation API does not yet expose full `rag_options` (may be extended later).