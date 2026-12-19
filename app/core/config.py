
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AI Post-Trade Exception Management Agent"
    app_version: str = "0.1.0"
    environment: str = "development"
    log_level: str = "INFO"

    # Phase 4A: OpenAI configuration.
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

    # Existing persistence configuration.
    database_path: str = "ptm_agent.db"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


#The lru_cache means the settings object is created once and reused.
@lru_cache
def get_settings() -> Settings:
    return Settings()
