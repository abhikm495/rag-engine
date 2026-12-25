"""Load the current user's active LLM/embedding configuration from the database."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.llm_embedding_config import LlmEmbeddingConfig
from app.models.user import User
from app.schemas.ai_runtime import AiRuntimeSettings


class AiRuntimeNotConfigured(Exception):
    """User has not saved and activated any model configuration."""

    def __init__(
        self,
        detail: str = "Save and activate a configuration under Model Settings first",
    ) -> None:
        self.detail = detail
        super().__init__(detail)


def load_ai_runtime_for_user(db: Session, user_id: int) -> AiRuntimeSettings:
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.active_llm_embedding_config_id:
        raise AiRuntimeNotConfigured()

    row = (
        db.query(LlmEmbeddingConfig)
        .filter(
            LlmEmbeddingConfig.id == user.active_llm_embedding_config_id,
            LlmEmbeddingConfig.user_id == user_id,
        )
        .first()
    )
    if not row:
        raise AiRuntimeNotConfigured(
            "The active configuration no longer exists; please select one again"
        )

    return AiRuntimeSettings.model_validate(row.config_json)