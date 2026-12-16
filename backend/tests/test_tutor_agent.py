"""Verification tests for the LangGraph Grade-Aware Socratic Tutor."""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator
from typing import Any

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from langchain_core.messages import AIMessage, ToolMessage
from sqlalchemy import select
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.agent.tools import verify_student_math_step
from app.agent.tutor_graph import build_system_prompt
from app.api.routes.tutor import get_tutor_llm_override
from app.db.models import Base, Question, Subject, User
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


class _MockTutorLLM:
    """Deterministic mock LLM supporting bind_tools and optional tool-call simulation."""

    def __init__(self, *, emit_math_tool_call: bool = False) -> None:
        self.emit_math_tool_call = emit_math_tool_call
        self.recorded_system_prompts: list[str] = []

    def bind_tools(self, tools: list[Any]) -> "_MockTutorLLM":
        return self

    async def ainvoke(self, messages: list[Any]) -> AIMessage:
        if messages:
            self.recorded_system_prompts.append(str(messages[0].content))

        has_tool_result = any(isinstance(m, ToolMessage) for m in messages)
        if self.emit_math_tool_call and not has_tool_result:
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "verify_student_math_step",
                        "args": {
                            "student_expression": "2*(x + 3)",
                            "target_expression": "2*x + 6",
                        },
                        "id": "call_verify_1",
                        "type": "tool_call",
                    }
                ],
            )

        return AIMessage(
            content="Great thinking! What happens if you apply that step next?"
        )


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


def test_verify_student_math_step_tool() -> None:
    """verify_student_math_step deterministically validates algebraic equivalence."""
    assert (
        verify_student_math_step.invoke(
            {"student_expression": "2*(x + 3)", "target_expression": "2*x + 6"}
        )
        == "VALID_STEP"
    )
    assert (
        verify_student_math_step.invoke(
            {"student_expression": "2*x + 5", "target_expression": "2*x + 6"}
        )
        == "INVALID_STEP"
    )
    assert (
        verify_student_math_step.invoke(
            {"student_expression": "???", "target_expression": "2*x + 6"}
        )
        == "UNPARSEABLE"
    )


def test_grade_6_vs_grade_8_system_prompts_differ() -> None:
    """Grade 6 and Grade 8 system prompts produce distinct grade-calibrated instructions."""
    common_kwargs = {
        "subject": "AMC_MATH",
        "topic": "Number Theory",
        "question_prompt": "Find the GCD of $24$ and $36$.",
        "passage_content": None,
        "solution_steps": ["Factor 24 and 36.", "Take common primes.", "Multiply."],
        "correct_answer": "12",
        "hint_level": 1,
        "student_draft": None,
    }
    prompt_g6 = build_system_prompt(grade_level=6, **common_kwargs)
    prompt_g8 = build_system_prompt(grade_level=8, **common_kwargs)

    assert prompt_g6 != prompt_g8
    assert "GRADE 6 TONE" in prompt_g6
    assert "everyday analogies" in prompt_g6
    assert "GRADE 8 TONE" in prompt_g8
    assert "prime factorization" in prompt_g8
    assert "HARD GUARDRAIL" in prompt_g6
    assert "HARD GUARDRAIL" in prompt_g8


async def test_hint_level_escalation_and_cap_with_tool_execution(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Hint level escalates 1 -> 2 -> 3 across consecutive messages and caps at 3."""
    await seed_database(db_session)
    user = await db_session.scalar(select(User).where(User.grade_level == 6))
    assert user is not None

    mock_llm = _MockTutorLLM(emit_math_tool_call=True)
    app.dependency_overrides[get_tutor_llm_override] = lambda: mock_llm

    start_resp = await client.post(
        "/api/tests/sessions",
        json={
            "user_id": str(user.id),
            "subject": "AMC_MATH",
            "mode": "PRACTICE",
        },
    )
    assert start_resp.status_code == 201
    q_data = start_resp.json()
    session_id = q_data["session_id"]
    question_id = q_data["question_id"]

    expected_levels = [(1, 2), (2, 1), (3, 0), (3, 0)]
    for idx, (expected_level, expected_remaining) in enumerate(expected_levels, start=1):
        chat_resp = await client.post(
            "/api/tutor/chat",
            json={
                "session_id": session_id,
                "question_id": question_id,
                "student_message": f"Help me with step {idx}",
                "current_draft_answer": "2*(x + 3)",
            },
        )
        assert chat_resp.status_code == 200
        body = chat_resp.json()
        assert body["hint_level"] == expected_level
        assert body["hints_remaining"] == expected_remaining
        assert body["step_verified"] is True
        assert len(body["reply_markdown"]) > 0

    history_resp = await client.get(f"/api/tutor/history/{session_id}/{question_id}")
    assert history_resp.status_code == 200
    history = history_resp.json()
    assert len(history) == 8  # 4 USER + 4 ASSISTANT messages


async def test_assessment_mode_returns_403(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """POST /api/tutor/chat rejects ASSESSMENT mode sessions with HTTP 403."""
    await seed_database(db_session)
    user = await db_session.scalar(select(User).where(User.grade_level == 8))
    assert user is not None

    app.dependency_overrides[get_tutor_llm_override] = lambda: _MockTutorLLM()

    start_resp = await client.post(
        "/api/tests/sessions",
        json={
            "user_id": str(user.id),
            "subject": "ELA",
            "mode": "ASSESSMENT",
        },
    )
    assert start_resp.status_code == 201
    q_data = start_resp.json()

    chat_resp = await client.post(
        "/api/tutor/chat",
        json={
            "session_id": q_data["session_id"],
            "question_id": q_data["question_id"],
            "student_message": "Can you give me a hint?",
        },
    )
    assert chat_resp.status_code == 403
