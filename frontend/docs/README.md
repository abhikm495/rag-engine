# Frontend documentation index

This directory describes the RAG Engine **web frontend** (Next.js 14 + Tailwind CSS): design choices, layered architecture, and how each module’s flows map to backend APIs.

| Document | Description |
|----------|-------------|
| [01-design-rationale.md](./01-design-rationale.md) | MVP principles, UX and visual direction, backend contract |
| [02-architecture.md](./02-architecture.md) | Directory layout, data flow, API layer, auth and errors |
| [03-business-logic.md](./03-business-logic.md) | Routes ↔ pages ↔ APIs ↔ user-action loops |
| [04-design-system.md](./04-design-system.md) | Color/type tokens, component conventions, globals |

Cross-reference backend overviews: [docs/architecture/tech-architecture.md](../../docs/architecture/tech-architecture.md), [docs/architecture/api-routes.md](../../docs/architecture/api-routes.md) (for code truth, see `routes.py` under `backend/app`).

Repository TODOs and optimization themes are in the root [README.md](../../README.md).