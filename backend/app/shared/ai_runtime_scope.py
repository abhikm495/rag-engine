"""Set AI runtime ContextVar for a synchronous code block."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Generator

from sqlalchemy.orm import Session

from app.shared.ai_runtime_context import reset_ai_runtime_token, set_ai_runtime_token
from app.shared.ai_runtime_loader import load_ai_runtime_for_user


@contextmanager
def ai_runtime_scope(db: Session, user_id: int) -> Generator[None, None, None]:
    rt = load_ai_runtime_for_user(db, user_id)
    tok = set_ai_runtime_token(rt)  # token to restore previous value
    try:
        yield
    finally:
        reset_ai_runtime_token(tok)