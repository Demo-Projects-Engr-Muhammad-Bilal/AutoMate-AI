"""Application settings loaded from environment variables (and an optional .env file)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    app_name: str = "AutoMate AI API"

    # Database: Supabase PostgreSQL in deployed environments. A SQLite URL is accepted
    # for local tests only.
    database_url: str = "sqlite:///./automate_dev.db"

    # LLM. "gemini" is the real provider. "mock" is a deterministic offline provider for
    # local development and automated tests; it is refused in production.
    llm_provider: Literal["gemini", "mock"] = "gemini"
    gemini_api_key: str | None = None
    # Verify the identifier against https://ai.google.dev/gemini-api/docs/models
    # (or scripts/list_gemini_models.py) before deploying.
    gemini_model: str = "gemini-3.5-flash"
    gemini_timeout_seconds: float = 30.0

    # Comma-separated list of allowed browser origins.
    cors_origins: str = "http://localhost:3000"

    max_history_messages: int = Field(default=20, ge=1, le=100)

    @field_validator("database_url")
    @classmethod
    def normalise_postgres_driver(cls, value: str) -> str:
        # Supabase hands out postgres:// or postgresql:// URLs; SQLAlchemy needs the psycopg driver name.
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value[len(prefix):]
        return value

    @model_validator(mode="after")
    def refuse_mock_in_production(self) -> "Settings":
        if self.app_env == "production" and self.llm_provider == "mock":
            raise ValueError("LLM_PROVIDER=mock is not allowed when APP_ENV=production")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
