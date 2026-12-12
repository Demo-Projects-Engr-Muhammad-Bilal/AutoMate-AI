"""Database engine and session management (SQLAlchemy 2.0, synchronous)."""

import logging
import ssl
from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import URL, Engine, create_engine, make_url, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger(__name__)

class Base(DeclarativeBase):
    pass


LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _postgres_connect_args(url: URL, root_cert: str | None) -> dict:
    """Encrypt every non-local PostgreSQL connection (Supabase).

    Default is the equivalent of libpq sslmode=require (encrypted, server certificate
    not verified, because Supabase signs with its own CA). Set DATABASE_SSL_ROOT_CERT to
    the CA file from Supabase > Database settings > SSL to verify the server as well.
    """
    if url.host in LOCAL_HOSTS:
        return {}
    if url.drivername.endswith("pg8000"):
        if root_cert:
            ctx = ssl.create_default_context(cafile=root_cert)
        else:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
        return {"ssl_context": ctx}
    # psycopg / libpq
    if root_cert:
        return {"sslmode": "verify-full", "sslrootcert": root_cert, "connect_timeout": 10}
    return {"sslmode": "require", "connect_timeout": 10}


@lru_cache
def get_engine() -> Engine:
    settings = get_settings()
    url = settings.database_url
    if url.startswith("sqlite"):
        return create_engine(url, connect_args={"check_same_thread": False})
    connect_args = _postgres_connect_args(make_url(url), settings.database_ssl_root_cert)
    # Small pool: Render free tier + Supabase connection limits.
    return create_engine(url, pool_pre_ping=True, pool_size=3, max_overflow=2,
                         pool_timeout=10, pool_recycle=600, connect_args=connect_args)


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def get_db() -> Iterator[Session]:
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def describe_database_url(raw_url: str) -> str:
    """Safe summary of the configured database (never includes the password)."""
    try:
        url = make_url(raw_url)
    except Exception:
        return "DATABASE_URL is not a valid database URL"
    if url.drivername.startswith("sqlite"):
        return "driver=sqlite"
    host = url.host or ""
    if host.endswith("pooler.supabase.com"):
        kind = "supabase-pooler"
    elif host.endswith("supabase.co"):
        kind = "supabase-direct"
    elif host in LOCAL_HOSTS:
        kind = "local"
    else:
        kind = "other"
    return f"driver={url.drivername} host_type={kind} port={url.port} database={url.database} has_password={bool(url.password)}"


def diagnose_database_error(exc: Exception, raw_url: str) -> str:
    """Turn a connection failure into an actionable hint without leaking secrets."""
    message = str(exc).lower()
    summary = describe_database_url(raw_url)
    if "pg8000" in message or "no module named" in message or "can't load plugin" in message:
        hint = "driver not installed: on Render DATABASE_URL must start with postgresql:// (not postgresql+pg8000://)"
    elif "password authentication failed" in message or "authentication failed" in message:
        hint = "wrong database password or user (check the password in the Supabase connection string)"
    elif "tenant or user not found" in message:
        hint = "Supabase pooler does not recognise the user: the user must be postgres.<project-ref>"
    elif "supabase-direct" in summary or "network is unreachable" in message or "could not translate host" in message:
        hint = "host unreachable: use the Supabase Session pooler string (host ends in pooler.supabase.com), not the direct connection"
    elif "has_password=False" in summary:
        hint = "DATABASE_URL has no password"
    elif "timeout" in message or "timed out" in message:
        hint = "connection timed out"
    elif "allow" in message and "list" in message or "restrict" in message:
        hint = "blocked by Supabase Network Restrictions: allow all IPs or add Render's outbound IPs"
    elif "server closed the connection" in message or "ssl" in message:
        hint = "connection closed during TLS/startup"
    else:
        hint = "unexpected error"
    return f"{type(exc).__name__}: {hint} [{summary}] detail: {_sanitize(str(exc), raw_url)}"


def _sanitize(text_: str, raw_url: str, limit: int = 400) -> str:
    """Single-line error text with the password removed."""
    try:
        password = make_url(raw_url).password
    except Exception:
        password = None
    if password:
        text_ = text_.replace(password, "***")
    return " ".join(text_.split())[:limit]


def check_database() -> bool:
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception as exc:
        logger.error("Database check failed: %s", diagnose_database_error(exc, get_settings().database_url))
        return False
