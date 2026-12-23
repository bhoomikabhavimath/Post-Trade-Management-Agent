from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    app_name: str = "AI Post-Trade Exception Management Agent"
    app_version: str = "0.1.0"
    environment: str = "development"
    log_level: str = "INFO"

    # Phase 4A: OpenAI investigation model.
    openai_api_key: str | None = Field(
        default=None,
        repr=False,
    )

    openai_model: str = "gpt-4.1-mini"

    openai_temperature: float = Field(
        default=0.0,
        ge=0.0,
        le=2.0,
    )

    openai_timeout_seconds: float = Field(
        default=30.0,
        gt=0.0,
    )

    enable_part_b: bool = False

    # Phase 4B: RAG embeddings and vector storage.
    openai_embedding_model: str = "text-embedding-3-small"

    policy_vector_store_path: str = "data/policy_vectors"

    # Comma-separated demo approver allowlist.
    authorized_approver_ids: str = ""

    # Persistence.
    database_path: str = "ptm_agent.db"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()