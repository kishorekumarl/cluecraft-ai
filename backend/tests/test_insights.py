"""Verification tests for Parent & Teacher Insights & CSV Export."""

from __future__ import annotations

import csv
import io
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

from app.db.models import (
    Base,
    Question,
    QuestionAttempt,
    QuestionType,
    SessionMode,
    SessionStatus,
    Subject,
    TestSession,
    User,
)
from app.db.session import get_db, normalize_async_database_url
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


async def _seed_insights_fixture(db: AsyncSession) -> User:
    user = User(
        email="maya.patel@cluecraft.edu",
        full_name="Maya Patel",
        grade_level=7,
    )
    db.add(user)
    await db.flush()

    q_math_1 = Question(
        subject=Subject.AMC_MATH,
        grade_level=7,
        topic="Number Theory",
        difficulty=2,
        question_type=QuestionType.MULTIPLE_CHOICE,
        prompt_latex="What is gcd(18, 24)?",
        choices=[{"label": "A", "text": "6"}, {"label": "B", "text": "12"}],
        correct_answer="A",
        solution_steps=["Factors of 18 and 24 share 6."],
    )
    q_math_2 = Question(
        subject=Subject.AMC_MATH,
        grade_level=7,
        topic="Number Theory",
        difficulty=3,
        question_type=QuestionType.MULTIPLE_CHOICE,
        prompt_latex="What is lcm(6, 8)?",
        choices=[{"label": "A", "text": "24"}, {"label": "B", "text": "48"}],
        correct_answer="A",
        solution_steps=["LCM of 6 and 8 is 24."],
    )
    q_ela = Question(
        subject=Subject.ELA,
        grade_level=7,
        topic="Inference",
        difficulty=2,
        question_type=QuestionType.MULTIPLE_CHOICE,
        prompt_latex="What does the narrator imply?",
        choices=[{"label": "A", "text": "Relief"}, {"label": "B", "text": "Anger"}],
        correct_answer="A",
        solution_steps=["Context clues show relief."],
    )
    q_sci = Question(
        subject=Subject.SCIENCE,
        grade_level=7,
        topic="Photosynthesis",
        difficulty=2,
        question_type=QuestionType.MULTIPLE_CHOICE,
        prompt_latex="Which gas is released?",
        choices=[{"label": "A", "text": "Oxygen"}, {"label": "B", "text": "Nitrogen"}],
        correct_answer="A",
        solution_steps=["Plants release oxygen."],
    )
    db.add_all([q_math_1, q_math_2, q_ela, q_sci])
    await db.flush()

    math_session = TestSession(
        user_id=user.id,
        subject=Subject.AMC_MATH,
        mode=SessionMode.AMC8_MOCK,
        current_difficulty=3,
        status=SessionStatus.COMPLETED,
    )
    ela_session = TestSession(
        user_id=user.id,
        subject=Subject.ELA,
        mode=SessionMode.PRACTICE,
        current_difficulty=2,
        status=SessionStatus.COMPLETED,
    )
    sci_session = TestSession(
        user_id=user.id,
        subject=Subject.SCIENCE,
        mode=SessionMode.PRACTICE,
        current_difficulty=2,
        status=SessionStatus.IN_PROGRESS,
    )
    db.add_all([math_session, ela_session, sci_session])
    await db.flush()

    # 4 attempts total:
    # - Math 1: correct, 0 hints, 30s
    # - Math 2: correct, 1 hint, 60s
    # - ELA: incorrect (blank), 3 hints, 90s
    # - Science: incorrect, 2 hints, 20s
    attempts = [
        QuestionAttempt(
            session_id=math_session.id,
            question_id=q_math_1.id,
            student_answer="A",
            is_correct=True,
            hints_used=0,
            time_spent_seconds=30,
        ),
        QuestionAttempt(
            session_id=math_session.id,
            question_id=q_math_2.id,
            student_answer="A",
            is_correct=True,
            hints_used=1,
            time_spent_seconds=60,
        ),
        QuestionAttempt(
            session_id=ela_session.id,
            question_id=q_ela.id,
            student_answer="",
            is_correct=False,
            hints_used=3,
            time_spent_seconds=90,
        ),
        QuestionAttempt(
            session_id=sci_session.id,
            question_id=q_sci.id,
            student_answer="B",
            is_correct=False,
            hints_used=2,
            time_spent_seconds=20,
        ),
    ]
    db.add_all(attempts)
    await db.commit()
    return user


async def test_insights_endpoint_computes_metrics(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """GET /api/users/{user_id}/insights computes KPIs, subjects, topics, and hints."""
    user = await _seed_insights_fixture(db_session)

    resp = await client.get(f"/api/users/{user.id}/insights")
    assert resp.status_code == 200
    data = resp.json()

    assert data["full_name"] == "Maya Patel"
    assert data["grade_level"] == 7
    assert data["total_questions_answered"] == 4
    assert data["overall_accuracy_pct"] == 50.0
    # 2 correct total; 1 solved with 0 hints -> 50.0%
    assert data["unassisted_solve_rate_pct"] == 50.0
    assert data["avg_time_per_question_seconds"] == 50.0
    assert data["mock_exam_best_score"] == 2

    subjects = {item["subject"]: item for item in data["subject_breakdown"]}
    assert subjects["AMC_MATH"]["status_label"] == "Strong"
    assert subjects["AMC_MATH"]["accuracy_pct"] == 100.0
    assert subjects["AMC_MATH"]["peak_difficulty"] == 3
    assert subjects["ELA"]["status_label"] == "Needs Focus"
    assert subjects["SCIENCE"]["status_label"] == "Needs Focus"
    assert subjects["SOCIAL_STUDIES"]["status_label"] == "Not Started"

    # Topic diagnostics sorted lowest accuracy first
    topics = data["topic_diagnostics"]
    assert len(topics) == 3
    assert topics[0]["accuracy_pct"] == 0.0
    assert topics[0]["mastery_tier"] == "Priority Focus"
    assert topics[-1]["topic"] == "Number Theory"
    assert topics[-1]["accuracy_pct"] == 100.0
    assert topics[-1]["mastery_tier"] == "Mastered"

    # Hint distribution 0..3
    hints = {item["hints_used"]: item for item in data["hint_distribution"]}
    assert hints[0]["count"] == 1
    assert hints[0]["accuracy_pct"] == 100.0
    assert hints[3]["count"] == 1
    assert hints[3]["accuracy_pct"] == 0.0

    assert 2 <= len(data["recommendations"]) <= 4


async def test_insights_csv_export(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """GET /api/users/{user_id}/insights/export.csv returns valid CSV rows."""
    user = await _seed_insights_fixture(db_session)

    resp = await client.get(f"/api/users/{user.id}/insights/export.csv")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/csv")
    disposition = resp.headers["content-disposition"]
    assert "attachment; filename=" in disposition
    assert "cluecraft_progress_maya_patel_" in disposition

    rows = list(csv.reader(io.StringIO(resp.text)))
    assert rows[0] == [
        "Date",
        "Session ID",
        "Mode",
        "Subject",
        "Grade Level",
        "Topic",
        "Difficulty (1-5)",
        "Student Answer",
        "Correct Answer",
        "Result (Correct/Incorrect/Blank)",
        "Hints Used (0-3)",
        "Time Spent (sec)",
    ]
    assert len(rows) == 5  # header + 4 attempts
    results = {row[9] for row in rows[1:]}
    assert results == {"Correct", "Incorrect", "Blank"}


async def test_insights_nonexistent_user_returns_404(client: AsyncClient) -> None:
    """Non-existent user_id returns HTTP 404 on both insights endpoints."""
    missing_id = uuid.uuid4()

    resp_json = await client.get(f"/api/users/{missing_id}/insights")
    assert resp_json.status_code == 404

    resp_csv = await client.get(f"/api/users/{missing_id}/insights/export.csv")
    assert resp_csv.status_code == 404


async def test_insights_openapi_paths_registered(client: AsyncClient) -> None:
    """OpenAPI schema exposes exact /api/users/{user_id}/insights paths."""
    resp = await client.get("/openapi.json")
    assert resp.status_code == 200
    paths = resp.json()["paths"]
    assert "/api/users/{user_id}/insights" in paths
    assert "/api/users/{user_id}/insights/export.csv" in paths
