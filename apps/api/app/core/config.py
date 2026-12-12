"""Application settings loaded from environment variables (and an optional .env file)."""

from functools import lru_cache
from urllib.parse import urlsplit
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
    # Seconds one customer message may spend on the model before no further calls are started.
    ai_time_budget_seconds: float = Field(default=45.0, ge=5.0, le=120.0)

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

    # Rate limits, "count/seconds" rules separated by commas (an empty value disables that rule).
    rate_limit_enabled: bool = True
    rate_limit_chat_ip: str = "10/60,60/3600,200/86400"
    rate_limit_chat_session: str = "4/10,8/60,60/3600"
    rate_limit_chat_repeat: str = "3/60"  # the same text in one session
    rate_limit_chat_new_ip: str = "10/3600,30/86400"  # new conversations, so new sessions don't help
    rate_limit_ai_global: str = "1500/86400"  # AI-answered messages site-wide, website and WhatsApp
    rate_limit_whatsapp: str = "8/60,60/3600,200/86400"  # per customer number
    rate_limit_public_read: str = "120/60"
    rate_limit_admin_ip: str = "600/60"
    rate_limit_salt: str | None = None  # salts the stored hashes; defaults to the database URL
    # Header the hosting proxy overwrites with the real client address (Render sits behind Cloudflare).
    client_ip_header: str = "cf-connecting-ip"

    # Characters of stored history sent to the model, newest first.
    max_history_chars: int = Field(default=24_000, ge=2_000, le=200_000)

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

    @field_validator("rate_limit_chat_ip", "rate_limit_chat_session", "rate_limit_chat_repeat",
                     "rate_limit_chat_new_ip", "rate_limit_ai_global", "rate_limit_whatsapp",
                     "rate_limit_public_read", "rate_limit_admin_ip")
    @classmethod
    def valid_rules(cls, value: str) -> str:
        for part in filter(None, (p.strip() for p in value.split(","))):
            limit, _, window = part.partition("/")
            if not (limit.isdigit() and window.isdigit() and int(limit) > 0 and int(window) > 0):
                raise ValueError('rate limits are written as "count/seconds", e.g. "10/60,100/3600"')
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
        """Where the website runs, used for password-recovery links: the first allowed CORS origin
        that is not a developer machine, since a deployment may list localhost first."""
        origins = [o for o in self.cors_origin_list if o != "*"]
        public = [o for o in origins if urlsplit(o).hostname not in ("localhost", "127.0.0.1")]
        return next(iter(public or origins), "http://localhost:3000")

    @property
    def cors_origin_list(self) -> list[str]:
        # Browsers send Origin without a trailing slash, so "https://x.vercel.app/" would never match.
        return [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
