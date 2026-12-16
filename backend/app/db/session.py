"""Async SQLAlchemy engine and session management with cloud PostgreSQL SSL support."""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from dotenv import load_dotenv
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

load_dotenv()

DEFAULT_DATABASE_URL = (
    "postgresql+asyncpg://postgres:postgres@localhost:5432/cluecraft"
)

_CLOUD_SSL_HOST_SUFFIXES = (
    "neon.tech",
    "supabase.co",
    "railway.app",
    "render.com",
)


def normalize_async_database_url(url: str) -> str:
    """Normalize PostgreSQL URLs to asyncpg and strip incompatible sslmode query params."""
    if url.startswith("postgres://"):
        url = "postgresql+asyncpg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://") :]

    parsed = urlparse(url)
    if parsed.query:
        filtered_params = [
            (k, v)
            for k, v in parse_qsl(parsed.query, keep_blank_values=True)
            if k.lower() not in {"sslmode", "channel_binding"}
        ]
        parsed = parsed._replace(query=urlencode(filtered_params))
        return urlunparse(parsed)

    return url


def should_use_ssl(raw_url: str) -> bool:
    """Determine whether asyncpg should connect with ssl='require'."""
    if os.getenv("DB_SSL", "").strip().lower() in {"1", "true", "yes"}:
        return True

    parsed = urlparse(raw_url)
    query_params = dict(parse_qsl(parsed.query))
    if query_params.get("sslmode", "").lower() in {"require", "verify-ca", "verify-full"}:
        return True

    hostname = (parsed.hostname or "").lower()
    return any(hostname.endswith(suffix) for suffix in _CLOUD_SSL_HOST_SUFFIXES)


def get_database_url() -> str:
    """Resolve the async PostgreSQL DATABASE_URL from environment variables."""
    raw_url = os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)
    return normalize_async_database_url(raw_url)


def create_async_db_engine(database_url: str | None = None) -> AsyncEngine:
    """Create a configured async SQLAlchemy engine with production pooling and SSL."""
    raw_url = database_url or os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)
    url = normalize_async_database_url(raw_url)
    echo = os.getenv("SQL_ECHO", "false").lower() in {"1", "true", "yes"}

    connect_args: dict[str, object] = {}
    if should_use_ssl(raw_url):
        connect_args["ssl"] = "require"

    return create_async_engine(
        url,
        echo=echo,
        pool_size=5,
        max_overflow=10,
        pool_pre_ping=True,
        connect_args=connect_args,
    )


engine: AsyncEngine = create_async_db_engine()

AsyncSessionLocal: async_sessionmaker[AsyncSession] = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async database session for request-scoped dependency injection."""
    async with AsyncSessionLocal() as session:
        yield session
