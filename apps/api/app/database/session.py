"""Database engine and session management (SQLAlchemy 2.0, synchronous)."""

import ssl
from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import URL, Engine, create_engine, make_url, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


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
        return {"sslmode": "verify-full", "sslrootcert": root_cert}
    return {"sslmode": "require"}


@lru_cache
def get_engine() -> Engine:
    settings = get_settings()
    url = settings.database_url
    if url.startswith("sqlite"):
        return create_engine(url, connect_args={"check_same_thread": False})
    connect_args = _postgres_connect_args(make_url(url), settings.database_ssl_root_cert)
    # Small pool: Render free tier + Supabase connection limits.
    return create_engine(url, pool_pre_ping=True, pool_size=3, max_overflow=2, connect_args=connect_args)


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def get_db() -> Iterator[Session]:
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def check_database() -> bool:
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
