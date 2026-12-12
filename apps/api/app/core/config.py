"""Application settings loaded from environment variables (and an optional .env file)."""

from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    app_name: str = "AutoMate AI API"

    # Database: Supabase PostgreSQL in deployed environments. A SQLite URL is accepted
    # for local tests only.
    database_url: str = "sqlite:///./automate_dev.db"
    # Optional path to Supabase's CA certificate; enables full server verification.
    database_ssl_root_cert: str | None = None

    # LLM. "gemini" is the real provider. "mock" is a deterministic offline provider for
    # local development and automated tests; it is refused in production.
    llm_provider: Literal["gemini", "mock"] = "gemini"
    gemini_api_key: str | None = None
    # Verify the identifier against https://ai.google.dev/gemini-api/docs/models
    # (or scripts/list_gemini_models.py) before deploying.
    gemini_model: str = "gemini-3.5-flash"
    # Tried in order when the primary model is overloaded (503), rate limited or unavailable.
    gemini_fallback_models: str = "gemini-3.5-flash-lite"
    gemini_timeout_seconds: float = 20.0

    # Comma-separated list of allowed browser origins.
    cors_origins: str = "http://localhost:3000"

    max_history_messages: int = Field(default=30, ge=1, le=100)
    max_tool_rounds: int = Field(default=5, ge=1, le=10)

    # Embeddings (RAG). "gemini" in real environments, "mock" for offline tests.
    embedding_provider: Literal["gemini", "mock"] = "gemini"
    embedding_model: str = "gemini-embedding-001"
    embedding_dimensions: int = 768  # must match vector(768) in the migration
    rag_top_k: int = Field(default=4, ge=1, le=10)
    rag_min_similarity: float = Field(default=0.62, ge=0.0, le=1.0)

    # Supabase Auth + Storage. The publishable (anon) key is public by design; the
    # backend never needs the service-role key.
    # Common alternative names are accepted too (dashboards and Supabase docs use several).
    supabase_url: str | None = Field(
        default=None, validation_alias=AliasChoices("SUPABASE_URL", "NEXT_PUBLIC_SUPABASE_URL", "SUPABASE_PROJECT_URL")
    )
    supabase_publishable_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "SUPABASE_PUBLISHABLE_KEY", "SUPABASE_ANON_KEY", "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY",
            "NEXT_PUBLIC_SUPABASE_ANON_KEY", "SUPABASE_KEY",
        ),
    )
    storage_bucket: str = "knowledge-base"
    max_upload_mb: int = Field(default=10, ge=1, le=50)

    # Vehicle images (Cloudinary). Server-side only; never sent to the browser.
    cloudinary_url: str | None = None
    cloudinary_cloud_name: str | None = None
    cloudinary_api_key: str | None = None
    cloudinary_api_secret: str | None = None

    # WhatsApp Cloud API (Meta). Server-side only.
    whatsapp_access_token: str | None = None
    whatsapp_phone_number_id: str | None = None
    whatsapp_verify_token: str | None = None
    whatsapp_app_secret: str | None = None
    whatsapp_graph_version: str = Field(default="v24.0", pattern=r"^v\d+\.\d+$")
    whatsapp_timeout_seconds: float = 15.0
    # Optional: comma-separated wa_ids allowed to use the bot (empty = everyone who messages the number).
    whatsapp_allowed_numbers: str = ""

    showroom_timezone: str = "Asia/Karachi"
    default_currency: str = "PKR"

    @field_validator("*", mode="before")
    @classmethod
    def strip_whitespace(cls, value):
        # Dashboard copy-paste often adds trailing spaces or newlines (seen on Render:
        # database "postgres " does not exist).
        if not isinstance(value, str):
            return value
        value = value.strip()
        # Values pasted with surrounding quotes ("https://...") are unquoted.
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1].strip()
        return value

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
        if self.app_env == "production" and self.embedding_provider == "mock":
            raise ValueError("EMBEDDING_PROVIDER=mock is not allowed when APP_ENV=production")
        if self.app_env == "production" and "*" in self.cors_origin_list:
            raise ValueError("CORS_ORIGINS must list exact origins in production; '*' is not allowed")
        return self

    @property
    def gemini_fallback_model_list(self) -> list[str]:
        return [m.strip() for m in self.gemini_fallback_models.split(",") if m.strip()]

    @property
    def whatsapp_receive_configured(self) -> bool:
        return bool(self.whatsapp_verify_token and self.whatsapp_app_secret)

    @property
    def whatsapp_send_configured(self) -> bool:
        return bool(self.whatsapp_access_token and self.whatsapp_phone_number_id)

    @property
    def whatsapp_allowed_list(self) -> set[str]:
        return {n.strip().lstrip("+") for n in self.whatsapp_allowed_numbers.split(",") if n.strip()}

    @property
    def supabase_base_url(self) -> str | None:
        return self.supabase_url.rstrip("/") if self.supabase_url else None

    @property
    def frontend_origin(self) -> str:
        """Where the website runs: the first allowed CORS origin (used for password-recovery links)."""
        origins = self.cors_origin_list
        return next((o for o in origins if o != "*"), "http://localhost:3000")

    @property
    def cors_origin_list(self) -> list[str]:
        # Browsers send Origin without a trailing slash, so "https://x.vercel.app/" would never match.
        return [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
