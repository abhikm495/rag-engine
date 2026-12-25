"""
LLM / embedding runtime settings (stored in DB, not .env)
"""

from pydantic import BaseModel, Field


class AiRuntimeSettings(BaseModel):
    """Aligns with former Settings LLM/embedding fields; used by factories and RAGAS."""

    embeddings_provider: str = Field(default="openai", description="openai | ollama")
    chat_provider: str = Field(default="openai", description="openai | ollama")

    openai_api_base: str = Field(default="https://api.openai.com/v1")
    openai_api_key: str = ""
    openai_model: str = Field(default="gpt-4")
    openai_embeddings_model: str = Field(default="text-embedding-ada-002")
    openai_embeddings_api_base: str = ""
    openai_embeddings_api_key: str = ""

    ollama_api_base: str = Field(default="http://localhost:11434")
    ollama_embeddings_api_base: str = ""
    ollama_model: str = Field(default="deepseek-r1:7b")
    ollama_embeddings_model: str = Field(default="nomic-embed-text")