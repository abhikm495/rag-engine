"""
Database session management
===========================
Creates the SQLAlchemy engine and manages sessions.

SQLAlchemy basics:
1. Engine: connection pool, talks to the database
2. Session: unit of work for queries and writes
3. get_db() yields one session per API request via dependency injection

Why yield:
- Code before yield runs at request start (open session)
- yield returns the session to the route
- Code after yield runs at request end (close session, release connection)
"""

from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

# Database engine with pooled connections
engine = create_engine(settings.get_database_url)

# Session factory — manual commit/flush
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """
    Database session dependency.

    Use: `db: Session = Depends(get_db)` on routes.
    FastAPI opens a session per request and closes it afterward.

    try/finally ensures the session is closed even on errors.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()