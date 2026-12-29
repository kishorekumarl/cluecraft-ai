"""Verification tests for Student Study Streaks, XP & Achievement Badges."""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator
from datetime import date, timedelta

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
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
    UserBadge,
)
from app.db.session import get_db, normalize_async_database_url
from app.main import app
from app.services.gamification_service import award_attempt_progress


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


async def _make_question(
    db: AsyncSession, subject: Subject, topic: str = "General"
) -> Question:
    q = Question(
        subject=subject,
        grade_level=7,
        topic=topic,
        difficulty=2,
        question_type=QuestionType.MULTIPLE_CHOICE,
        prompt_latex="Sample?",
        choices=[{"label": "A", "text": "1"}, {"label": "B", "text": "2"}],
        correct_answer="A",
        solution_steps=["Step 1"],
    )
    db.add(q)
    await db.flush()
    return q


async def test_xp_awards_and_completion_bonus(db_session: AsyncSession) -> None:
    """XP awards (15 unassisted, 10 assisted, 5 incorrect, +25 completion) accumulate."""
    user = User(email="xp@cluecraft.edu", full_name="XP Student", grade_level=7)
    db_session.add(user)
    await db_session.flush()

    q = await _make_question(db_session, Subject.AMC_MATH)
    session = TestSession(
        user_id=user.id,
        subject=Subject.AMC_MATH,
        mode=SessionMode.PRACTICE,
        current_difficulty=2,
        status=SessionStatus.IN_PROGRESS,
    )
    db_session.add(session)
    await db_session.flush()

    # 1. Unassisted correct -> +15 XP
    a1 = QuestionAttempt(
        session_id=session.id,
        question_id=q.id,
        student_answer="A",
        is_correct=True,
        hints_used=0,
        time_spent_seconds=10,
    )
    db_session.add(a1)
    u1 = await award_attempt_progress(db_session, user, a1, session)
    assert u1.xp_earned == 15
    assert u1.total_xp == 15

    # 2. Assisted correct -> +10 XP
    a2 = QuestionAttempt(
        session_id=session.id,
        question_id=q.id,
        student_answer="A",
        is_correct=True,
        hints_used=1,
        time_spent_seconds=10,
    )
    db_session.add(a2)
    u2 = await award_attempt_progress(db_session, user, a2, session)
    assert u2.xp_earned == 10
    assert u2.total_xp == 25

    # 3. Incorrect + session COMPLETED -> 5 + 25 = 30 XP
    session.status = SessionStatus.COMPLETED
    a3 = QuestionAttempt(
        session_id=session.id,
        question_id=q.id,
        student_answer="B",
        is_correct=False,
        hints_used=0,
        time_spent_seconds=10,
    )
    db_session.add(a3)
    u3 = await award_attempt_progress(db_session, user, a3, session)
    assert u3.xp_earned == 30
    assert u3.total_xp == 55


async def test_daily_streak_increment_flat_and_reset(db_session: AsyncSession) -> None:
    """Consecutive days increment streak, same day stays flat, 2-day gap resets to 1."""
    user = User(email="streak@cluecraft.edu", full_name="Streak Kid", grade_level=6)
    db_session.add(user)
    await db_session.flush()

    q = await _make_question(db_session, Subject.ELA)
    session = TestSession(
        user_id=user.id,
        subject=Subject.ELA,
        mode=SessionMode.PRACTICE,
        current_difficulty=2,
        status=SessionStatus.IN_PROGRESS,
    )
    db_session.add(session)
    await db_session.flush()

    a = QuestionAttempt(
        session_id=session.id,
        question_id=q.id,
        student_answer="A",
        is_correct=True,
        hints_used=0,
        time_spent_seconds=10,
    )
    db_session.add(a)

    day1 = date(2026, 12, 1)
    await award_attempt_progress(db_session, user, a, session, today=day1)
    assert user.current_streak == 1

    # Same day -> flat
    await award_attempt_progress(db_session, user, a, session, today=day1)
    assert user.current_streak == 1

    # Next day -> increment
    day2 = day1 + timedelta(days=1)
    await award_attempt_progress(db_session, user, a, session, today=day2)
    assert user.current_streak == 2

    # 2-day gap -> reset to 1, longest_streak preserved at 2
    day4 = day2 + timedelta(days=2)
    await award_attempt_progress(db_session, user, a, session, today=day4)
    assert user.current_streak == 1
    assert user.longest_streak == 2


async def test_badges_unassisted_ace_and_four_subject_explorer_idempotent(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """UNASSISTED_ACE and FOUR_SUBJECT_EXPLORER unlock without duplicate UserBadge rows."""
    user = User(email="badges@cluecraft.edu", full_name="Badge Hunter", grade_level=8)
    db_session.add(user)
    await db_session.flush()

    for subj in Subject:
        q = await _make_question(db_session, subj)
        sess = TestSession(
            user_id=user.id,
            subject=subj,
            mode=SessionMode.PRACTICE,
            current_difficulty=3,
            status=SessionStatus.IN_PROGRESS,
        )
        db_session.add(sess)
        await db_session.flush()

        # 2 unassisted correct per subject = 8 total unassisted (>= 5)
        for _ in range(2):
            att = QuestionAttempt(
                session_id=sess.id,
                question_id=q.id,
                student_answer="A",
                is_correct=True,
                hints_used=0,
                time_spent_seconds=12,
            )
            db_session.add(att)
            await award_attempt_progress(db_session, user, att, sess)

    await db_session.commit()

    # Verify no duplicate UserBadge rows
    badge_count = await db_session.scalar(
        select(func.count(UserBadge.id)).where(UserBadge.user_id == user.id)
    )
    earned_codes = set(
        (
            await db_session.scalars(
                select(UserBadge.badge_code).where(UserBadge.user_id == user.id)
            )
        ).all()
    )
    assert "UNASSISTED_ACE" in earned_codes
    assert "FOUR_SUBJECT_EXPLORER" in earned_codes
    assert badge_count == len(earned_codes)

    resp = await client.get(f"/api/users/{user.id}/gamification")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_xp"] == 8 * 15
    assert data["level"] == 2
    earned_from_api = {b["badge_code"] for b in data["badges"] if b["earned"]}
    assert {"UNASSISTED_ACE", "FOUR_SUBJECT_EXPLORER"}.issubset(earned_from_api)
