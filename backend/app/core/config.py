"""
Application configuration
=========================
Loads settings from .env and environment variables for use across the project.

Precedence (highest to lowest):
1. System environment variables
2. Values in .env
3. Field defaults
"""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve project-root .env (backend/app/core/ -> repo root)
ENV_FILE_PATH = Path(__file__).resolve().parent.parent.parent.parent / ".env"


class Settings(BaseSettings):
    """
    Application settings.

    Loaded via pydantic-settings from .env and environment variables.
    Field defines types, defaults, and env aliases.
    """

    # ---------- Project ----------
    PROJECT_NAME: str = Field(default="RAG Engine", alias="PROJECT_NAME")
    VERSION: str = Field(default="0.1.0", alias="VERSION")
    API_V1_STR: str = Field(default="/api", alias="API_V1_STR")  # API route prefix
    DEBUG: bool = Field(
        default=False, alias="DEBUG"
    )  # When True, enables verbose LangChain logging

    # Database
    MYSQL_SERVER: str = Field(default="localhost", alias="MYSQL_SERVER")
    MYSQL_PORT: int = Field(default=3306, alias="MYSQL_PORT")
    MYSQL_USER: str = Field(default="root", alias="MYSQL_USER")
    MYSQL_PASSWORD: str = Field(default="123456", alias="MYSQL_PASSWORD")
    MYSQL_DATABASE: str = Field(default="rag_engine", alias="MYSQL_DATABASE")

    @property
    def get_database_url(self) -> str:
        """Build MySQL URL for SQLAlchemy Engine."""
        return (
            f"mysql+mysqlconnector://{self.MYSQL_USER}:{self.MYSQL_PASSWORD}"
            f"@{self.MYSQL_SERVER}:{self.MYSQL_PORT}/{self.MYSQL_DATABASE}"
        )

    # ---------- JWT: login issuance / protected route validation ----------
    SECRET_KEY: str = Field(
        default="change-me", alias="SECRET_KEY"
    )  # JWT signing key; use a long random string in production
    ALGORITHM: str = Field(default="HS256", alias="ALGORITHM")  # JWT algorithm; rarely change
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(
        default=10080, alias="ACCESS_TOKEN_EXPIRE_MINUTES"
    )  # Token TTL (10080 min = 7 days); adjust per product needs

    # ---------- MinIO object storage ----------
    MINIO_ENDPOINT: str = Field(default="localhost:9000", alias="MINIO_ENDPOINT")
    MINIO_ACCESS_KEY: str = Field(default="minioadmin", alias="MINIO_ACCESS_KEY")
    MINIO_SECRET_KEY: str = Field(default="minioadmin", alias="MINIO_SECRET_KEY")
    MINIO_BUCKET_NAME: str = Field(default="documents", alias="MINIO_BUCKET_NAME")

    # ---------- Vector database (MVP: Chroma only) ----------
    CHROMA_DB_HOST: str = Field(default="localhost", alias="CHROMA_DB_HOST")
    CHROMA_DB_PORT: int = Field(default=8001, alias="CHROMA_DB_PORT")

    # ---------- RAG ingest global fallback; KB parent-child ingest switch takes precedence ----------
    RAG_PARENT_CHILD_INGEST: bool = Field(
        default=False, alias="RAG_PARENT_CHILD_INGEST"
    )

    # LLM / embedding API keys are stored in DB via model settings, not here or .env

    # ---------- Pydantic V2 ----------
    model_config = SettingsConfigDict(
        env_file=ENV_FILE_PATH,
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )


# Global settings singleton — import via `from app.core.config import settings`
settings = Settings()