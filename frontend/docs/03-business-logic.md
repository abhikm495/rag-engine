# Frontend business logic

Organized by **user tasks**: page paths from [`PATH`](../src/lib/routes.ts), APIs from [`lib/api/endpoints.ts`](../src/lib/api/endpoints.ts). If this conflicts with root `docs/architecture/api-routes.md`, **`backend/app/modules/**/routes*.py` wins**.

---

## 1. Authentication

| Page | Path | Main actions | API |
|------|------|--------------|-----|
| Login | `/login` | Submit credentials; store `localStorage.token` | `POST /api/auth/token` (OAuth2 form) |
| Register | `/register` | Register, then typically login | `POST /api/auth/register` |

**Notes**:

- Dashboard [`layout`](../src/app/dashboard/layout.tsx) redirects to login without a token.
- `fetchApi` attaches Bearer; on 401 clears token and redirects to login.

---

## 2. Knowledge base

| Page | Path | Main actions | APIs (selected) |
|------|------|--------------|-----------------|
| List | `/dashboard/knowledge-base` | List, open detail / create | `GET /api/knowledge-base` |
| Create | `…/new` | Create | `POST /api/knowledge-base` |
| Detail | `…/[id]` | Upload, preview chunks, process, poll, retrieval test, delete docs | See “Document pipeline” below |
| Edit | `…/[id]/edit` | Edit name/description | `PUT /api/knowledge-base/{id}` |
| Document detail | `…/[id]/documents/[docId]` | Single doc info, **replace file** (same-name overwrite) | `GET …/documents/{docId}`, `knowledgeBaseApi.replaceDocument` |
| Chunk citation detail | `…/[id]/chunks/[chunkId]` | Show `document_chunks` body and doc link (from chat citations) | `GET /api/knowledge-base/{kbId}/chunks/{chunkId}` (`knowledgeBaseApi.getChunk`) |

### 2.1 Document pipeline (detail page core)

Implemented in [`useDocumentPipeline`](../src/hooks/useDocumentPipeline.ts), matching UI flow upload → preview → process → wait:

1. **Upload**: `POST /api/knowledge-base/{kbId}/documents/upload` (`FormData`, field `files`).
2. **Preview** (optional): `POST …/documents/preview`, body: `document_ids` (upload `upload_id`) and optional `chunk_size` / `chunk_overlap`.
3. **Process**: `POST …/documents/process`, body: upload result array; response includes `task_id` list.
4. **Poll**: `GET …/documents/tasks?task_ids=…` (comma-separated), ~3s interval; `fetchKb` refreshes detail for documents and `processing_tasks`.
5. **Refresh resume**: Pending `task_id` from `pending_upload_tasks` is merged into polling so progress survives reload.

**Other**:

- **Replace ingested document (same name)**: Document detail **Replace file** → `knowledgeBaseApi.replaceDocument(kbId, docId, file, { chunk_size, chunk_overlap })` → `POST /api/knowledge-base/{kbId}/documents/{docId}/replace?chunk_size=…&chunk_overlap=…` (`FormData` field **`file`**). Page fields for max chars per chunk / overlap; empty uses 1000 / 200 (backend + `form-defaults.ts`). Local filename must match `file_name` (validated both sides). Server overwrites MinIO and incremental vectors; **synchronous**—large files may need higher `NEXT_PUBLIC_API_TIMEOUT_MS`.
- **Cleanup temp files**: `POST /api/knowledge-base/cleanup` (global); rules in root `docs/architecture/api-routes.md` for `/cleanup` (no “older than N hours” rule).
- **Retrieval test**: `POST /api/knowledge-base/test-retrieval`, body: `query`, `kb_id`, `top_k`.
- **Delete**: single `DELETE …/documents/{docId}`; batch `POST …/documents/batch-delete`.

---

## 3. Chat (RAG)

| Page | Path | Main actions | APIs |
|------|------|--------------|------|
| Chat | `/dashboard/chat` | List, create, select session, send (stream), delete / batch delete | Below |

Implementation: [`useChatSession`](../src/hooks/useChatSession.ts) + [`chat-stream`](../src/lib/chat-stream.ts).

1. **List**: `GET /api/chat?skip=&limit=`.
2. **Select session**: `GET /api/chat/{id}`; map `messages` to UI; assistant history with `__LLM_RESPONSE__` splits body and citations like streaming.
3. **Create**: `POST /api/chat`, body: `title`, `knowledge_base_ids`; KB list from `GET /api/knowledge-base`.
4. **Send message**: `POST /api/chat/{chatId}/messages`, body: `{ messages, rag_options? }`. `messages` is **full history**, last user; `rag_options` matches backend `RagPipelineOptions` (Top-K, query rewrite, multi-KB, hybrid, multi-route, rerank, parent-child, etc.) via **RAG retrieval options** panel (`RagOptionsBar` + `DEFAULT_RAG_OPTIONS` / `parseChatRagTopK` in `lib/form-defaults.ts`). Omit `rag_options` for default Native vector (`top_k=4`). Response is **SSE**; parse `data:` JSON and accumulate `text` and citations.
5. **Citation detail**: When `metadata` has `kb_id` and `chunk_id`, open `PATH.chunkDetail(kbId, chunkId)` in a new tab.
6. **Delete**: `DELETE /api/chat/{id}`; batch `POST /api/chat/batch-delete`, body: `{ chat_ids: number[] }`.

---

## 4. RAG evaluation

| Page | Path | Main actions | APIs (selected) |
|------|------|--------------|-----------------|
| List | `/dashboard/evaluation` | List, open detail, delete | `GET /api/evaluation`, `DELETE /api/evaluation/{id}` (supports `force`) |
| Create | `…/new` | Pick type/metrics, fill cases, create | `GET /api/evaluation/types`, `POST /api/evaluation` |
| Detail | `…/[id]` | Load task, run, refresh status, view results, import JSON, delete | Below |

Detail layer: [`useEvaluationTaskDetail`](../src/hooks/useEvaluationTaskDetail.ts) + [`evaluation-task-utils`](../src/lib/evaluation-task-utils.ts).

1. **Load/refresh task**: Prefer `GET /api/evaluation/resolve/{id}` (200 with `ok: false` if missing); then full `task`.
2. **Results**: `GET /api/evaluation/{id}/results`.
3. **Run**: `POST /api/evaluation/{id}/run` (background); user clicks refresh to merge task + results—**no auto poll**.
4. **Import cases**: `POST /api/evaluation/{id}/test-cases/import`.
5. **Dedup/cache**: Per `taskId`, resolve requests deduped under Strict Mode; missing ids cached in `sessionStorage`.

---

## 5. LLM / embedding configuration

| Page | Path | Main actions | APIs |
|------|------|--------------|------|
| Model config | `/dashboard/model-config` | List, create, edit, activate, delete | `GET/POST /api/llm-configs`, `PUT/POST activate/DELETE …/{id}` |

Config JSON shape matches backend `AiRuntimeSettings`; see [`AiRuntimeSettings`](../src/lib/api/types.ts).

---

## 6. Dashboard home

| Page | Path | Role |
|------|------|------|
| Home | `/dashboard` | Entry points and brief stats for KB / chat / evaluation (per page implementation) |

---

## 7. Dependency diagram

```mermaid
flowchart TB
  subgraph pages [App Pages]
    Login[login/register]
    KB[knowledge-base/*]
    Chat[chat]
    Eval[evaluation/*]
    LLM[model-config]
  end
  subgraph hooks [Hooks]
    UDP[useDocumentPipeline]
    UCS[useChatSession]
    UET[useEvaluationTaskDetail]
  end
  subgraph api [lib/api]
    EP[endpoints]
    CL[client/fetchApi]
  end
  KB --> UDP
  Chat --> UCS
  Eval --> UET
  Login --> EP
  LLM --> EP
  UDP --> EP
  UCS --> EP
  UET --> EP
  EP --> CL
```

When adding pages, update this file and [`README.md`](./README.md).

---

## Appendix: UI implementation

Page interactions are covered above; **visuals and Tailwind semantics** follow [`04-design-system.md`](./04-design-system.md)—avoid new unconstrained gray/blue utility classes on new pages.