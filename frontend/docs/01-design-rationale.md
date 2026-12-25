# Frontend design approach

## 1. Goals and scope (MVP)

- **Goal**: Provide a **usable, maintainable** admin UI for backend capabilities—auth, knowledge bases, streaming RAG chat, evaluation, and LLM configuration—with stable happy paths over feature breadth.
- **Boundaries**:
  - No full-site OpenAPI codegen or React Query by default (lower setup and cognitive load).
  - Do not invent APIs or data shapes the backend does not expose.
  - Keep streaming chat on raw `fetch` so it is not bound to default JSON client timeouts.

## 2. Contract with the backend

- The frontend treats FastAPI REST (and SSE) as the **single source of truth**; DTO types live in [`src/lib/api/types.ts`](../src/lib/api/types.ts), aligned with `backend/app/schemas` and route responses.
- **Message history**: There is no separate GET “message list”; history comes from **`GET /api/chat/{id}`** in the `messages` field. Switching sessions loads the full chat via `chatApi.get`.
- **Environment**:
  - `NEXT_PUBLIC_API_URL`: backend base URL (default `http://localhost:8000`).
  - `NEXT_PUBLIC_API_TIMEOUT_MS`: non-streaming timeout (ms, bounded); see [`client.ts`](../src/lib/api/client.ts).

## 3. UX and visual direction (frontend-design aligned)

- **Typography**: Root layout uses **Fraunces (display) + IBM Plex Sans (body)** ([`src/app/layout.tsx`](../src/app/layout.tsx)) instead of generic Inter/Roboto “AI UI” defaults.
- **Color and tokens**: Semantic colors in [`tailwind.config.ts`](../tailwind.config.ts)—`ink`, `canvas`, `surface`, `accent`, etc. Prefer **tokens** in components; primary buttons/links use `accent`, avoid stacking raw `gray-*` / `blue-*` on pages. See **[04-design-system.md](./04-design-system.md)** for mappings and disabled states.
- **Status semantics**: Evaluation tasks use [`EvaluationStatusBadge`](../src/components/EvaluationStatusBadge.tsx) (amber / sky / emerald / rose) for pending / running / completed / failed; status colors stay distinct from brand `accent`.
- **Background and motion**: [`globals.css`](../src/app/globals.css) uses low-contrast radial gradients; `.stagger-reveal` staggers list entrance.
- **Chat and knowledge base**: Chat, KB detail, evaluation create, etc. share Dashboard shell tokens (RAG options cards, bubbles, Toast, confirm dialogs).

## 4. Auth and route protection

- **Token**: JWT in `localStorage` (key `token`); `Authorization: Bearer <token>` added in [`fetchApi`](../src/lib/api/client.ts).
- **Protection**: [`dashboard/layout.tsx`](../src/app/dashboard/layout.tsx) redirects to login when no token (client-side; no Edge Middleware cookies, matching storage choice).
- **401**: `fetchApi` clears token and navigates to `/login`.

## 5. Maintainability conventions

- **Route constants**: Always import `PATH` from [`src/lib/routes.ts`](../src/lib/routes.ts).
- **Side effects and complex state**: Centralize in `src/hooks` (e.g. `useChatSession`, `useEvaluationTaskDetail`, `useDocumentPipeline`); pages focus on layout and composition.
- **Comments**: New modules should document dependent backend paths, polling/SSE behavior, and edge cases in top-of-file English JSDoc for API change reviews.