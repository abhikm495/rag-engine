# Development roadmap (suggested)

Recommended order from “runs locally” to “demonstrable and iterable,” aligned with the current code layout.

## Phase 1: Environment and data layer

1. Start **MySQL, Chroma, MinIO** with `docker-compose.infra.yml` or your own services.
2. Configure the root `.env` (see `.env.example`), aligned with [Settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) fields.
3. Start the backend; confirm `GET /api/health` and **Alembic migrations** succeed in `lifespan` (see [FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/)).

## Phase 2: Authentication and model configuration

1. Complete register/login and verify the JWT flow.
2. In “Model configuration,” save and enable an **LLM + embedding** pair so `active_llm_embedding_config_id` is valid.

## Phase 3: Knowledge base and RAG

1. Create a knowledge base → upload documents → wait for processing (vectors in Chroma, metadata in MySQL).
2. Create a chat linked to the knowledge base → send a message and verify **streaming answers** and citation format.

## Phase 4: Evaluation and operations (optional)

1. Wire **RAGAS** evaluation tasks; review metrics and cost.
2. Production: rotate `SECRET_KEY`, restrict CORS, use HTTPS, back up MySQL and Chroma volumes, etc.

## Relationship to README TODOs and optimization themes

- **Phases 1–4** here describe the recommended learning/deployment sequence from environment to production.
- Root [README.md](../../README.md) **“TODO items”** and **“future optimization directions”** list repository-level checklists and medium/long-term themes. Use phases to get running first, then README items for tests, CI, security, and UX.

## References

- [LangChain RAG tutorial](https://python.langchain.com/docs/tutorials/rag/)
- [Alembic tutorial](https://alembic.sqlalchemy.org/en/latest/tutorial.html)