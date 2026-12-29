"""Verification tests for targeted weak-topic practice & missed-question drill mode."""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.api.routes.tutor import get_tutor_llm_override
from app.db.models import Base, Question, QuestionType, Subject, User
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


async def _seed_targeted_questions(db: AsyncSession) -> tuple[User, list[Question]]:
    user = User(
        email="sam.chen@cluecraft.edu",
        full_name="Sam Chen",
        grade_level=7,
    )
    db.add(user)
    await db.flush()

    q_comb_1 = Question(
        subject=Subject.AMC_MATH,
        grade_level=7,
        topic="Combinatorics",
        difficulty=3,
        question_type=QuestionType.MULTIPLE_CHOICE,
        prompt_latex="How many ways can 3 books be arranged?",
        choices=[{"label": "A", "text": "6"}, {"label": "B", "text": "3"}],
        correct_answer="A",
        solution_steps=["3! = 6."],
    )
    q_comb_2 = Question(
        subject=Subject.AMC_MATH,
        grade_level=7,
        topic="Combinatorics",
        difficulty=4,
        question_type=QuestionType.MULTIPLE_CHOICE,
        prompt_latex="How many subsets does a 3-element set have?",
        choices=[{"label": "A", "text": "8"}, {"label": "B", "text": "6"}],
        correct_answer="A",
        solution_steps=["2^3 = 8."],
    )
    q_geo = Question(
        subject=Subject.AMC_MATH,
        grade_level=7,
        topic="Geometry",
        difficulty=3,
        question_type=QuestionType.MULTIPLE_CHOICE,
        prompt_latex="What is the area of a 3x4 rectangle?",
        choices=[{"label": "A", "text": "12"}, {"label": "B", "text": "14"}],
        correct_answer="A",
        solution_steps=["3 * 4 = 12."],
    )
    db.add_all([q_comb_1, q_comb_2, q_geo])
    await db.commit()
    return user, [q_comb_1, q_comb_2, q_geo]


async def test_topic_filter_pulls_topic_first_then_falls_back(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Starting a session with topic_filter='Combinatorics' exhausts Combinatorics first."""
    user, _ = await _seed_targeted_questions(db_session)

    start_resp = await client.post(
        "/api/tests/sessions",
        json={
            "user_id": str(user.id),
            "subject": "AMC_MATH",
            "mode": "PRACTICE",
            "topic_filter": "Combinatorics",
        },
    )
    assert start_resp.status_code == 201
    q1 = start_resp.json()
    assert q1["topic"] == "Combinatorics"
    assert q1["topic_filter"] == "Combinatorics"
    session_id = q1["session_id"]

    # Answer first Combinatorics question -> should pull second Combinatorics question
    sub1 = await client.post(
        "/api/tests/submit",
        json={
            "session_id": session_id,
            "question_id": q1["question_id"],
            "student_answer": "A",
            "hints_used": 0,
            "time_spent_seconds": 15,
        },
    )
    assert sub1.status_code == 200
    q2 = sub1.json()["next_question"]
    assert q2 is not None
    assert q2["topic"] == "Combinatorics"

    # Answer second Combinatorics question -> now falls back to Geometry
    sub2 = await client.post(
        "/api/tests/submit",
        json={
            "session_id": session_id,
            "question_id": q2["question_id"],
            "student_answer": "A",
            "hints_used": 0,
            "time_spent_seconds": 15,
        },
    )
    assert sub2.status_code == 200
    q3 = sub2.json()["next_question"]
    assert q3 is not None
    assert q3["topic"] == "Geometry"


async def test_missed_review_queue_retry_and_tutor_chat(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Incorrect answers enter review-queue, MISSED_REVIEW serves them, and tutor works."""
    user, questions = await _seed_targeted_questions(db_session)

    # Start normal practice and answer first question incorrectly
    start_resp = await client.post(
        "/api/tests/sessions",
        json={
            "user_id": str(user.id),
            "subject": "AMC_MATH",
            "mode": "PRACTICE",
        },
    )
    assert start_resp.status_code == 201
    q1 = start_resp.json()
    missed_qid = q1["question_id"]

    await client.post(
        "/api/tests/submit",
        json={
            "session_id": q1["session_id"],
            "question_id": missed_qid,
            "student_answer": "B",
            "hints_used": 0,
            "time_spent_seconds": 25,
        },
    )

    # Review queue should show 1 missed question
    rq_resp = await client.get(f"/api/users/{user.id}/review-queue")
    assert rq_resp.status_code == 200
    rq = rq_resp.json()
    assert rq["missed_questions_count"] == 1
    assert rq["missed_by_subject"]["AMC_MATH"] == 1

    # Launch MISSED_REVIEW session
    missed_start = await client.post(
        "/api/tests/sessions",
        json={
            "user_id": str(user.id),
            "subject": "AMC_MATH",
            "mode": "MISSED_REVIEW",
        },
    )
    assert missed_start.status_code == 201
    mq = missed_start.json()
    assert mq["question_id"] == missed_qid
    assert mq["mode"] == "MISSED_REVIEW"

    # Tutor chat should work normally during MISSED_REVIEW
    class _FakeToolChatModel(FakeListChatModel):
        def bind_tools(self, tools, **kwargs):
            return self

    fake_llm = _FakeToolChatModel(responses=["Think about how many choices you have first."])
    app.dependency_overrides[get_tutor_llm_override] = lambda: fake_llm
    tutor_resp = await client.post(
        "/api/tutor/chat",
        json={
            "session_id": mq["session_id"],
            "question_id": missed_qid,
            "student_message": "I am stuck on this one.",
            "requested_hint_level": 1,
        },
    )
    assert tutor_resp.status_code == 200
    assert "choices" in tutor_resp.json()["reply_markdown"]

    # Answer the missed question correctly -> removes from pending missed queue
    retry_sub = await client.post(
        "/api/tests/submit",
        json={
            "session_id": mq["session_id"],
            "question_id": missed_qid,
            "student_answer": "A",
            "hints_used": 1,
            "time_spent_seconds": 20,
        },
    )
    assert retry_sub.status_code == 200
    assert retry_sub.json()["is_correct"] is True
    assert retry_sub.json()["next_question"] is None

    rq_after = await client.get(f"/api/users/{user.id}/review-queue")
    assert rq_after.status_code == 200
    assert rq_after.json()["missed_questions_count"] == 0
