"""Async verification tests for FastAPI test engine, grader, and adaptive puller."""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.db.models import Base, Question, QuestionType, Subject, User
from app.db.session import get_db, normalize_async_database_url
from app.main import app
from app.services.grader import AMCMathGrader, ELAGrader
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


def test_amc_math_grader_symbolic_equivalence() -> None:
    """AMCMathGrader validates equivalent fractions, decimals, radicals, and fallback strings."""
    grader = AMCMathGrader()

    frac_q = Question(
        subject=Subject.AMC_MATH,
        grade_level=7,
        topic="Algebra",
        difficulty=2,
        question_type=QuestionType.NUMERIC_INPUT,
        prompt_latex="Compute $3/4$.",
        choices=None,
        correct_answer="3/4",
        solution_steps=["Divide 3 by 4."],
    )
    assert grader.grade(frac_q, "0.75") is True
    assert grader.grade(frac_q, "6/8") is True
    assert grader.grade(frac_q, "0.74") is False

    radical_q = Question(
        subject=Subject.AMC_MATH,
        grade_level=8,
        topic="Geometry",
        difficulty=4,
        question_type=QuestionType.NUMERIC_INPUT,
        prompt_latex="Simplify $\\sqrt{18}$.",
        choices=None,
        correct_answer="sqrt(18)",
        solution_steps=["Factor out 9."],
    )
    assert grader.grade(radical_q, "3*sqrt(2)") is True
    assert grader.grade(radical_q, "2*sqrt(3)") is False

    ela_grader = ELAGrader()
    ela_q = Question(
        subject=Subject.ELA,
        grade_level=6,
        topic="Grammar",
        difficulty=2,
        question_type=QuestionType.MULTIPLE_CHOICE,
        prompt_latex="Pick B.",
        choices=[{"label": "A", "text": "a"}, {"label": "B", "text": "b"}],
        correct_answer="B",
        solution_steps=["B is right."],
    )
    assert ela_grader.grade(ela_q, "  b ") is True
    assert ela_grader.grade(ela_q, "A") is False


async def test_start_session_does_not_leak_answers(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """POST /api/tests/sessions must not expose correct_answer or solution_steps."""
    await seed_database(db_session)
    user = await db_session.scalar(select(User).where(User.grade_level == 6))
    assert user is not None

    resp = await client.post(
        "/api/tests/sessions",
        json={
            "user_id": str(user.id),
            "subject": "AMC_MATH",
            "mode": "PRACTICE",
        },
    )
    assert resp.status_code == 201
    data = resp.json()

    assert "correct_answer" not in data
    assert "solution_steps" not in data
    assert data["session_progress"]["answered_count"] == 0
    assert data["session_progress"]["correct_count"] == 0
    assert data["session_progress"]["current_difficulty"] == 2


async def test_adaptive_difficulty_and_no_duplicate_questions(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Difficulty adjusts up/flat/down based on correctness & hints, and never repeats questions."""
    await seed_database(db_session)
    user = await db_session.scalar(select(User).where(User.grade_level == 7))
    assert user is not None

    start_resp = await client.post(
        "/api/tests/sessions",
        json={
            "user_id": str(user.id),
            "subject": "AMC_MATH",
            "mode": "PRACTICE",
        },
    )
    assert start_resp.status_code == 201
    current_q = start_resp.json()
    session_id = current_q["session_id"]
    seen_question_ids = {current_q["question_id"]}

    # Grade 7 starts at difficulty 3
    assert current_q["session_progress"]["current_difficulty"] == 3

    # 1. Unassisted correct answer -> difficulty increases to 4
    q1 = await db_session.scalar(
        select(Question).where(Question.id == current_q["question_id"])
    )
    assert q1 is not None
    sub1 = await client.post(
        "/api/tests/submit",
        json={
            "session_id": session_id,
            "question_id": current_q["question_id"],
            "student_answer": q1.correct_answer,
            "time_spent_seconds": 25,
            "hints_used": 0,
        },
    )
    assert sub1.status_code == 200
    d1 = sub1.json()
    assert d1["is_correct"] is True
    assert d1["updated_difficulty"] == 4
    assert d1["next_question"] is not None
    current_q = d1["next_question"]
    assert current_q["question_id"] not in seen_question_ids
    seen_question_ids.add(current_q["question_id"])

    # 2. Correct answer WITH hints -> difficulty stays flat at 4
    q2 = await db_session.scalar(
        select(Question).where(Question.id == current_q["question_id"])
    )
    assert q2 is not None
    sub2 = await client.post(
        "/api/tests/submit",
        json={
            "session_id": session_id,
            "question_id": current_q["question_id"],
            "student_answer": q2.correct_answer,
            "time_spent_seconds": 30,
            "hints_used": 2,
        },
    )
    assert sub2.status_code == 200
    d2 = sub2.json()
    assert d2["is_correct"] is True
    assert d2["updated_difficulty"] == 4
    assert d2["next_question"] is not None
    current_q = d2["next_question"]
    assert current_q["question_id"] not in seen_question_ids
    seen_question_ids.add(current_q["question_id"])

    # 3. Wrong answer -> difficulty decreases to 3
    sub3 = await client.post(
        "/api/tests/submit",
        json={
            "session_id": session_id,
            "question_id": current_q["question_id"],
            "student_answer": "__wrong_answer__",
            "time_spent_seconds": 15,
            "hints_used": 0,
        },
    )
    assert sub3.status_code == 200
    d3 = sub3.json()
    assert d3["is_correct"] is False
    assert d3["updated_difficulty"] == 3
    assert d3["next_question"] is not None
    assert d3["next_question"]["question_id"] not in seen_question_ids

    # 4. Verify summary endpoint analytics
    summary_resp = await client.get(f"/api/tests/sessions/{session_id}/summary")
    assert summary_resp.status_code == 200
    summary = summary_resp.json()
    assert summary["total_answered"] == 3
    assert summary["total_correct"] == 2
    assert summary["total_hints_used"] == 2
    assert summary["status"] == "IN_PROGRESS"
    assert len(summary["accuracy_by_topic"]) >= 1
