# RAG evaluation and model configuration

## Model configuration (shared for chat / embeddings / evaluation)

In this project, **mutable LLM and embedding parameters** (API keys, base URL, model names, providers, etc.) are stored per user in `llm_embedding_configs.config_json`; `users.active_llm_embedding_config_id` points to the currently enabled configuration.

Loading logic is in `app/shared/ai_runtime_loader.py`. At runtime, settings are passed through `ContextVar` (`app/shared/ai_runtime_context.py`) within a request for:

- `LLMFactory` (`app/shared/llm/llm_factory.py`) — chat and RAGAS scoring, etc.;
- `EmbeddingsFactory` (`app/shared/embedding/embedding_factory.py`) — document vectorization and embedding-based metrics.

Supported chat/embedding providers follow the code (e.g. **openai**, **ollama**). OpenAI-compatible gateways can use `openai` with a custom `base_url`. See [LangChain chat models](https://python.langchain.com/docs/integrations/chat/) and [Embeddings](https://python.langchain.com/docs/integrations/text_embedding/).

Root `.env.example` variables such as `CHAT_PROVIDER`, `OPENAI_*` may be used for local scripts or legacy notes; **use in-app “Model configuration” and the database** for production.

## RAG evaluation (RAGAS)

The evaluation module uses **RAGAS** ([official docs](https://docs.ragas.io/)); metric implementations live in `app/modules/evaluation/ragas_eval.py`, etc. Ensure:

1. The user has configured and enabled LLM/embedding settings;
2. Evaluation tasks use the same runtime as production, or an explicitly separated config;
3. RAGAS version matches `requirements.txt` to avoid API incompatibility.

When debugging, use [Pydantic Settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) and backend logs to confirm loaded `AiRuntimeSettings` fields.