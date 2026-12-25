"""
Development only: drop database tables in dependency order (dangerous; do not use in production).

Usage (from the backend directory)::

    python scripts/clean_db.py

If the schema changes, update the DROP order and table names below accordingly.
"""
from __future__ import annotations

import sys
from pathlib import Path

# Ensure `app` can be imported when running as a script
_BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from sqlalchemy import create_engine, text  # noqa: E402

from app.core.config import settings  # noqa: E402


def clean_database() -> None:
    engine = create_engine(settings.get_database_url)
    with engine.connect() as conn:
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
        # Child / association tables first
        for table in (
            "evaluation_results",
            "evaluation_test_cases",
            "evaluation_tasks",
            "processing_tasks",
            "document_chunks",
            "chat_knowledge_bases",
            "documents",
            "document_uploads",
            "messages",
            "chats",
            "knowledge_bases",
            "llm_embedding_configs",
            "api_keys",
            "users",
            "alembic_version",
        ):
            conn.execute(text(f"DROP TABLE IF EXISTS {table}"))
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 1"))
        conn.commit()


if __name__ == "__main__":
    clean_database()
    print("Database tables cleared (development environment)")