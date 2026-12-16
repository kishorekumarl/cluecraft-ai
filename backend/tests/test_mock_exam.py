"""Verification tests for Timed AMC 8 Mock Exam Mode."""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from langchain_core.messages import AIMessage
from sqlalchemy import select
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.api.routes.tutor import get_tutor_llm_override
from app.db.models import Base, Question, SessionMode, TestSession, User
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


class _MockReviewLLM:
    def bind_tools(self, tools: list[Any]) -> "_MockReviewLLM":
        return self

    async def ainvoke(self, messages: list[Any]) -> AIMessage:
        return AIMessage(content="Here is how to approach this AMC 8 problem.")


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


async def test_mock_exam_lifecycle_scoring_and_tutor_guardrail(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Verify start, auto-save, flag, expiration rejection, +1/0 scoring, and tutor 403->200."""
    await seed_database(db_session)
    user = await db_session.scalar(select(User).where(User.grade_level == 7))
    assert user is not None

    app.dependency_overrides[get_tutor_llm_override] = lambda: _MockReviewLLM()

    # 1. Start mock exam
    start_resp = await client.post(
        "/api/mock-exam/start",
        json={"user_id": str(user.id)},
    )
    assert start_resp.status_code == 201
    exam = start_resp.json()
    session_id = exam["session_id"]
    questions = exam["questions"]
    assert len(questions) == 15  # 15 seeded AMC_MATH questions
    assert len({q["question_id"] for q in questions}) == len(questions)

    expires_at = datetime.fromisoformat(exam["expires_at"])
    server_now = datetime.fromisoformat(exam["server_now"])
    delta_seconds = (expires_at - server_now).total_seconds()
    assert 2395 <= delta_seconds <= 2405

    # 2. Tutor chat is blocked (403) while AMC8_MOCK is IN_PROGRESS
    blocked_tutor = await client.post(
        "/api/tutor/chat",
        json={
            "session_id": session_id,
            "question_id": questions[0]["question_id"],
            "student_message": "Give me a hint!",
        },
    )
    assert blocked_tutor.status_code == 403

    # 3. Auto-save 1 correct answer + flag, leave the rest blank
    q0_obj = await db_session.scalar(
        select(Question).where(Question.id == questions[0]["question_id"])
    )
    assert q0_obj is not None
    patch_resp = await client.patch(
        f"/api/mock-exam/{session_id}/answer",
        json={
            "question_id": questions[0]["question_id"],
            "student_answer": q0_obj.correct_answer,
            "is_flagged": True,
        },
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["is_flagged"] is True

    # Reload state preserves saved_answers
    reload_resp = await client.get(f"/api/mock-exam/{session_id}")
    assert reload_resp.status_code == 200
    assert (
        reload_resp.json()["saved_answers"][questions[0]["question_id"]][
            "student_answer"
        ]
        == q0_obj.correct_answer
    )

    # 4. Submit exam -> scores +1 for q0, 0 for blanks
    submit_resp = await client.post(f"/api/mock-exam/{session_id}/submit")
    assert submit_resp.status_code == 200
    result = submit_resp.json()
    assert result["total_score"] == 1
    assert result["max_score"] == len(questions)
    assert result["answered_count"] == 1
    assert result["blank_count"] == len(questions) - 1

    # 5. PATCH after completion is rejected (400)
    late_patch = await client.patch(
        f"/api/mock-exam/{session_id}/answer",
        json={
            "question_id": questions[1]["question_id"],
            "student_answer": "A",
        },
    )
    assert late_patch.status_code == 400

    # 6. Tutor chat is unlocked (200) after submission for post-exam review
    review_tutor = await client.post(
        "/api/tutor/chat",
        json={
            "session_id": session_id,
            "question_id": questions[0]["question_id"],
            "student_message": "Explain this problem.",
        },
    )
    assert review_tutor.status_code == 200


async def test_mock_exam_rejects_expired_patch(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """PATCH /api/mock-exam/{session_id}/answer rejects updates after expires_at + grace."""
    await seed_database(db_session)
    user = await db_session.scalar(select(User).where(User.grade_level == 6))
    assert user is not None

    start_resp = await client.post(
        "/api/mock-exam/start",
        json={"user_id": str(user.id)},
    )
    assert start_resp.status_code == 201
    session_id = start_resp.json()["session_id"]
    q_id = start_resp.json()["questions"][0]["question_id"]

    # Force expires_at into the past
    session_obj = await db_session.scalar(
        select(TestSession).where(TestSession.id == session_id)
    )
    assert session_obj is not None
    assert session_obj.mode == SessionMode.AMC8_MOCK
    session_obj.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    await db_session.commit()

    expired_patch = await client.patch(
        f"/api/mock-exam/{session_id}/answer",
        json={"question_id": q_id, "student_answer": "A"},
    )
    assert expired_patch.status_code == 400
