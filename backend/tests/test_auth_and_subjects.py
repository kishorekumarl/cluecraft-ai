"""Verification tests for student auth, Science & Social Studies, and dashboard."""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.agent.tutor_graph import build_system_prompt
from app.db.models import Base, Question
from app.db.session import get_db, normalize_async_database_url
from app.main import app
from scripts.seed_questions import seed_database


def _get_test_database_url() -> str:
    raw = (
        os.getenv("TEST_DATABASE_URL")
        or os.getenv("DATABASE_URL")
        or "postgresql+asyncpg://kishorekuamarloganathan@localhost:5432/cluecraft_test"
    )
    return normalize_async_database_url(raw)


@pytest_asyncio.fixture
async def db_engine() -> AsyncGenerator[AsyncEngine, None]:
    """Create a fresh schema on the PostgreSQL test database for each test."""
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
    """Provide an async SQLAlchemy session bound to the test engine."""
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
    """Provide an httpx.AsyncClient wired to FastAPI with overridden get_db."""

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
    app.dependency_overrides.clear()


async def test_register_duplicate_and_login(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Registering a student, rejecting duplicate email (409), and logging in works."""
    await seed_database(db_session)

    reg_resp = await client.post(
        "/api/auth/register",
        json={
            "email": "jordan.lee@cluecraft.edu",
            "full_name": "Jordan Lee",
            "grade_level": 7,
            "password": "securepassword123",
            "avatar_icon": "telescope",
        },
    )
    assert reg_resp.status_code == 201
    reg_data = reg_resp.json()
    assert reg_data["token_type"] == "bearer"
    assert len(reg_data["access_token"]) > 20
    assert reg_data["user"]["email"] == "jordan.lee@cluecraft.edu"
    assert reg_data["user"]["avatar_icon"] == "telescope"

    # Duplicate email -> 409
    dup_resp = await client.post(
        "/api/auth/register",
        json={
            "email": "jordan.lee@cluecraft.edu",
            "full_name": "Jordan Duplicate",
            "grade_level": 7,
            "password": "anotherpassword",
        },
    )
    assert dup_resp.status_code == 409

    # Valid login -> 200
    login_ok = await client.post(
        "/api/auth/login",
        json={
            "email": "jordan.lee@cluecraft.edu",
            "password": "securepassword123",
        },
    )
    assert login_ok.status_code == 200
    assert login_ok.json()["user"]["id"] == reg_data["user"]["id"]

    # Invalid password -> 401
    login_bad = await client.post(
        "/api/auth/login",
        json={
            "email": "jordan.lee@cluecraft.edu",
            "password": "wrongpassword",
        },
    )
    assert login_bad.status_code == 401

    # Demo users endpoint returns the 3 seeded accounts
    demo_resp = await client.get("/api/auth/demo-users")
    assert demo_resp.status_code == 200
    assert len(demo_resp.json()) == 3


async def test_science_and_social_studies_sessions_and_dashboard(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Students can run SCIENCE and SOCIAL_STUDIES sessions and view aggregated dashboard stats."""
    await seed_database(db_session)

    reg_resp = await client.post(
        "/api/auth/register",
        json={
            "email": "sam.taylor@cluecraft.edu",
            "full_name": "Sam Taylor",
            "grade_level": 7,
            "password": "password123",
        },
    )
    assert reg_resp.status_code == 201
    user_id = reg_resp.json()["user"]["id"]

    for subject in ("SCIENCE", "SOCIAL_STUDIES"):
        start_resp = await client.post(
            "/api/tests/sessions",
            json={
                "user_id": user_id,
                "subject": subject,
                "mode": "PRACTICE",
            },
        )
        assert start_resp.status_code == 201
        q_data = start_resp.json()
        assert q_data["subject"] == subject
        assert q_data["passage"] is not None

        q_obj = await db_session.scalar(
            select(Question).where(Question.id == q_data["question_id"])
        )
        assert q_obj is not None

        sub_resp = await client.post(
            "/api/tests/submit",
            json={
                "session_id": q_data["session_id"],
                "question_id": q_data["question_id"],
                "student_answer": q_obj.correct_answer,
                "time_spent_seconds": 18,
            },
        )
        assert sub_resp.status_code == 200
        assert sub_resp.json()["is_correct"] is True

    dash_resp = await client.get(f"/api/users/{user_id}/dashboard")
    assert dash_resp.status_code == 200
    dash = dash_resp.json()
    assert dash["user"]["id"] == user_id
    assert dash["overall_accuracy"] == 1.0
    assert dash["highest_difficulty_by_subject"]["SCIENCE"] >= 3
    assert dash["highest_difficulty_by_subject"]["SOCIAL_STUDIES"] >= 3
    assert len(dash["recent_sessions"]) == 2


def test_tutor_prompts_for_science_and_social_studies() -> None:
    """LangGraph tutor generates subject-appropriate personas for SCIENCE and SOCIAL_STUDIES."""
    sci_prompt = build_system_prompt(
        grade_level=7,
        subject="SCIENCE",
        topic="Life Science",
        question_prompt="Identify the control group.",
        passage_content="Tank A received 0 mL fertilizer.",
        solution_steps=["A control group receives no treatment."],
        correct_answer="A",
        hint_level=1,
        student_draft=None,
    )
    assert "SCIENCE PERSONA" in sci_prompt
    assert "independent, dependent, and control variables" in sci_prompt

    ss_prompt = build_system_prompt(
        grade_level=8,
        subject="SOCIAL_STUDIES",
        topic="Civics",
        question_prompt="What does Madison mean?",
        passage_content="Ambition must be made to counteract ambition.",
        solution_steps=["Check paragraph 1."],
        correct_answer="B",
        hint_level=1,
        student_draft=None,
    )
    assert "SOCIAL STUDIES PERSONA" in ss_prompt
    assert "primary source excerpts" in ss_prompt
