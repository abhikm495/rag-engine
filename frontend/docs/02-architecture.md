# Frontend architecture

## 1. Stack

| Layer | Choice |
|-------|--------|
| Framework | Next.js 14 (App Router) |
| Language | TypeScript |
| Styling | Tailwind CSS 3.x + semantic tokens ([`04-design-system.md`](./04-design-system.md)) + global [`globals.css`](../src/app/globals.css) |
| Rendering | Dashboard pages mostly `"use client"` with browser-side data fetching |

## 2. Directory layout (logical layers)

```
frontend/src/
├── app/                    # App Router: pages, layouts, metadata
│   ├── layout.tsx          # Root: fonts, global body
│   ├── login|register/     # Auth pages
│   └── dashboard/          # Logged-in: layout enforces token
├── components/             # Reusable UI (chat, Toast, ConfirmDialog, etc.)
├── hooks/                  # Page data and side effects
└── lib/                    # Non-UI utilities and API
    ├── api/                # HTTP client + DTOs + module endpoints
    ├── routes.ts           # PATH and breadcrumbs
    ├── api-errors.ts       # FastAPI detail parsing
    ├── chat-stream.ts      # SSE lines and RAG context in history
    ├── evaluation-task-utils.ts
    └── …
```

**Layering** (refactor plan):

```text
Page (app/.../page.tsx)
    → Hooks (hooks/useXxx.ts)  [optional for complex pages]
    → API (lib/api/endpoints.ts → client.fetchApi)
    → FastAPI backend
```

## 3. API layer

| File | Responsibility |
|------|----------------|
| [`api/types.ts`](../src/lib/api/types.ts) | TypeScript interfaces aligned with Pydantic |
| [`api/client.ts`](../src/lib/api/client.ts) | `API_BASE`, `DEFAULT_TIMEOUT_MS`, `ApiError`, `fetchApi`, `api.get/post/put/delete` |
| [`api/endpoints.ts`](../src/lib/api/endpoints.ts) | `authApi`, `knowledgeBaseApi`, `chatApi`, `llmConfigApi`, `evaluationApi` |
| [`api/index.ts`](../src/lib/api/index.ts) | Barrel export; `import … from "@/lib/api"` |

**Special cases**:

- **`chatApi.sendMessage`**: Native `fetch` for long-lived SSE; not wrapped by `fetchApi` Abort timeout; same auth headers and `API_BASE`.
- **204**: `fetchApi` returns `null` for DELETE with no body.

## 4. Errors and toasts

- Business errors: JSON `detail` via [`parseFastApiErrorBody`](../src/lib/api-errors.ts); throws [`ApiError`](../src/lib/api/client.ts) with `status`.
- Global toasts: [`Toast`](../src/components/Toast.tsx); destructive actions: [`ConfirmDialog`](../src/components/ConfirmDialog.tsx).

## 5. Routing and layout

- [`PATH`](../src/lib/routes.ts): single source for `Link` / `router.replace`.
- **Breadcrumbs**: `breadcrumbsForPath(pathname)` matches sidebar navigation.
- **Full-bleed**: `DASHBOARD_FULL_BLEED_PATHS` (includes chat) removes `main` padding for full-width chat.

## 6. Backend module mapping (summary)

| Backend prefix | Frontend aggregate |
|----------------|-------------------|
| `/api/auth` | `authApi` + login/register pages |
| `/api/knowledge-base` | `knowledgeBaseApi` + `useDocumentPipeline`; document detail “replace file” via `replaceDocument(…, chunkParams)` |
| `/api/chat` | `chatApi` + `useChatSession` |
| `/api/evaluation` | `evaluationApi` + `useEvaluationTaskDetail` + `evaluation-task-utils` |
| `/api/llm-configs` | `llmConfigApi` + model config page |

Detailed flows: [03-business-logic.md](./03-business-logic.md).