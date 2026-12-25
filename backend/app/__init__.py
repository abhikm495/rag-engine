"""
RAG Engine backend application package
=======================================
- ``app.modules``: routes, use cases, and repositories by domain (auth / knowledge / chat / evaluation / llm_config)
- ``app.shared``: cross-cutting infrastructure (embeddings, LLM, vector store, runtime config)
- ``app.models`` / ``app.schemas``: ORM and API contracts (centralized for Alembic and OpenAPI)
- ``app.core`` / ``app.db``: configuration, security, database sessions
"""