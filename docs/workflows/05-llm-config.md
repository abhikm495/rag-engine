# LLM configuration module

## Table of contents

- [Overview](#overview)
- [API endpoints](#api-endpoints)
- [Configuration structure](#configuration-structure)
- [Activation](#activation)
- [Key code](#key-code)

## Overview

Lets users manage multiple LLM/embedding configurations and activate one for global use.

**Source**: `app/modules/llm_config/`

## API endpoints

| Method | Endpoint | Function |
|--------|----------|----------|
| GET | `/api/llm-configs` | List all configs and active config ID |
| POST | `/api/llm-configs` | Create configuration |
| PUT | `/api/llm-configs/{config_id}` | Update configuration |
| POST | `/api/llm-configs/{config_id}/activate` | Activate configuration |
| DELETE | `/api/llm-configs/{config_id}` | Delete configuration (204) |

There is no separate “get by ID” endpoint; the list response includes full config payloads.

## Configuration structure

### AiRuntimeSettings

```python
class AiRuntimeSettings(BaseModel):
    # Embeddings provider
    embeddings_provider: Literal["openai", "ollama"]

    # Chat LLM provider
    chat_provider: Literal["openai", "ollama"]

    # OpenAI LLM config
    openai_api_base: str | None = None
    openai_api_key: str | None = None
    openai_model: str | None = None

    # OpenAI embeddings config
    openai_embeddings_api_base: str | None = None
    openai_embeddings_api_key: str | None = None
    openai_embeddings_model: str | None = None

    # Ollama LLM config
    ollama_api_base: str | None = None
    ollama_model: str | None = None

    # Ollama embeddings config
    ollama_embeddings_api_base: str | None = None
    ollama_embeddings_model: str | None = None
```

### Database storage

```python
# LlmEmbeddingConfig model
class LlmEmbeddingConfig(Base):
    id: int
    user_id: int
    name: str
    config_json: dict  # AiRuntimeSettings JSON
    is_active: bool = False
```

### Example configuration

```json
{
  "embeddings_provider": "openai",
  "chat_provider": "openai",
  "openai_api_base": "https://api.openai.com/v1",
  "openai_api_key": "sk-...",
  "openai_model": "gpt-4",
  "openai_embeddings_api_base": "https://api.openai.com/v1",
  "openai_embeddings_api_key": "sk-...",
  "openai_embeddings_model": "text-embedding-3-small",
  "ollama_api_base": null,
  "ollama_model": null,
  "ollama_embeddings_api_base": null,
  "ollama_embeddings_model": null
}
```

## Activation

### Activation flow

```
User selects config → POST /{config_id}/activate
    │
    ▼
UserRepository.set_active_config(config_id)
    │
    ├──► Clear is_active on other configs for this user
    │
    └──► Set is_active=True on target config
```

### Global usage

```python
# app/shared/ai_runtime_loader.py
def load_user_runtime_settings(user_id: int) -> AiRuntimeSettings:
    """Load the user's active configuration from the database"""
    config = db.query(LlmEmbeddingConfig).filter(
        LlmEmbeddingConfig.user_id == user_id,
        LlmEmbeddingConfig.is_active == True
    ).first()

    if not config:
        raise RequiresActiveConfigError()

    return AiRuntimeSettings(**config.config_json)
```

## Key code

### routes.py

```python
@router.post("/{config_id}/activate", response_model=Schema)
async def activate_config(
    config_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Activate the given configuration"""
    config = service.activate_config(db, current_user.id, config_id)
    return config
```

### service.py

```python
def activate_config(
    db: Session,
    user_id: int,
    config_id: int
) -> LlmEmbeddingConfig:
    """Activate configuration"""
    # Deactivate other configs
    db.query(LlmEmbeddingConfig).filter(
        LlmEmbeddingConfig.user_id == user_id,
        LlmEmbeddingConfig.is_active == True
    ).update({"is_active": False})

    # Activate target
    config = db.query(LlmEmbeddingConfig).filter(
        LlmEmbeddingConfig.id == config_id,
        LlmEmbeddingConfig.user_id == user_id
    ).first()

    if not config:
        raise ConfigNotFoundError()

    config.is_active = True
    db.commit()
    return config
```

### Factory

```python
# app/shared/llm/openai.py
class OpenAILLM:
    def __init__(self, settings: AiRuntimeSettings):
        self.client = OpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_api_base
        )
        self.model = settings.openai_model

# app/shared/llm/factory.py
class LLMFactory:
    @staticmethod
    def create(settings: AiRuntimeSettings) -> BaseLLM:
        if settings.chat_provider == "openai":
            return OpenAILLM(settings)
        elif settings.chat_provider == "ollama":
            return OllamaLLM(settings)
        else:
            raise ValueError(f"Unknown provider: {settings.chat_provider}")
```