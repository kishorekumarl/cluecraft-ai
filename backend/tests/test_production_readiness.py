"""Verification tests for cloud database SSL normalization, /api/health, and rate limiting."""

from __future__ import annotations

import os
import uuid
from collections.abc import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.rate_limit import limiter
from app.db.models import Base
from app.db.session import (
    get_db,
    normalize_async_database_url,
    should_use_ssl,
)
from app.main import app


def _get_test_database_url() -> str:
    raw = (
        os.getenv("TEST_DATABASE_URL")
        or os.getenv("DATABASE_URL")
        or "postgresql+asyncpg://kishorekuamarloganathan@localhost:5432/cluecraft_test"
    )
    return normalize_async_database_url(raw)


@pytest_asyncio.fixture
async def db_engine() -> AsyncGenerator[AsyncEngine, None]:
    engine = create_async_engine(_get_test_database_url(), pool_pre_ping=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield engine
    finally:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        await engine.dispose()


@pytest_asyncio.fixture
async def db_session(db_engine: AsyncEngine) -> AsyncGenerator[AsyncSession, None]:
    session_factory = async_sessionmaker(
        bind=db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
    app.dependency_overrides.clear()


def test_database_url_normalization_and_ssl_detection() -> None:
    """postgres:// and sslmode=require are normalized safely for asyncpg."""
    neon_url = "postgres://user:pass@ep-cool-123.us-east-2.aws.neon.tech/cluecraft?sslmode=require&channel_binding=require"
    normalized = normalize_async_database_url(neon_url)
    assert normalized == "postgresql+asyncpg://user:pass@ep-cool-123.us-east-2.aws.neon.tech/cluecraft"
    assert "sslmode" not in normalized
    assert should_use_ssl(neon_url) is True

    local_url = "postgresql+asyncpg://postgres:postgres@localhost:5432/cluecraft"
    assert normalize_async_database_url(local_url) == local_url
    assert should_use_ssl(local_url) is False


async def test_health_endpoint_returns_db_connected(client: AsyncClient) -> None:
    """GET /api/health returns 200 with database='connected'."""
    resp = await client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "database": "connected"}


async def test_tutor_chat_rate_limiting_returns_429(client: AsyncClient) -> None:
    """Exceeding 20/minute on POST /api/tutor/chat returns HTTP 429 when limiter is enabled."""
    prev_enabled = limiter.enabled
    limiter.enabled = True
    limiter.reset()
    try:
        payload = {
            "session_id": str(uuid.uuid4()),
            "question_id": str(uuid.uuid4()),
            "student_message": "Give me a clue",
        }
        statuses = []
        for _ in range(21):
            resp = await client.post("/api/tutor/chat", json=payload)
            statuses.append(resp.status_code)

        assert 429 in statuses
        assert statuses[-1] == 429
    finally:
        limiter.reset()
        limiter.enabled = prev_enabled
