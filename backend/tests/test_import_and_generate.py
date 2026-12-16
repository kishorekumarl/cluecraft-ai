"""Verification tests for bulk question importer and SymPy-verified generator."""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator
from typing import Any

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.api.routes.admin_questions import get_generator_llm_override
from app.db.models import Base, Passage, Question, QuestionType, Subject
from app.db.session import get_db, normalize_async_database_url
from app.main import app
from app.schemas.import_schemas import ImportChoiceItem, QuestionPackPayload
from app.services.question_generator import (
    _GeneratedQuestionItem,
    _GeneratedQuestionPack,
    generate_question_pack,
    verify_generated_math_item,
)
from app.services.question_importer import import_question_pack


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


def _sample_pack() -> QuestionPackPayload:
    return QuestionPackPayload.model_validate(
        {
            "pack_name": "sample_ela_pack",
            "passages": [
                {
                    "external_ref": "ela_g7_solar_wind_01",
                    "title": "Solar Wind and Earth's Magnetosphere",
                    "content": (
                        "Every second, the Sun releases a stream of charged particles known as "
                        "the solar wind. Earth's magnetic field deflects most of these particles, "
                        "protecting our atmosphere and creating auroras near the poles."
                    ),
                    "grade_level": 7,
                    "lexile_band": "990L",
                }
            ],
            "questions": [
                {
                    "subject": "ELA",
                    "grade_level": 7,
                    "topic": "Reading Comprehension",
                    "difficulty": 2,
                    "question_type": "MULTIPLE_CHOICE",
                    "passage_ref": "ela_g7_solar_wind_01",
                    "prompt_latex": "What protects Earth's atmosphere from most solar wind particles?",
                    "choices": [
                        {"label": "A", "text": "Ocean currents"},
                        {"label": "B", "text": "Earth's magnetic field"},
                        {"label": "C", "text": "Volcanic ash"},
                        {"label": "D", "text": "Lunar gravity"},
                    ],
                    "correct_answer": "B",
                    "solution_steps": [
                        "Re-read the second sentence of the passage.",
                        "It states that Earth's magnetic field deflects most charged particles.",
                    ],
                }
            ],
        }
    )


def test_question_pack_payload_rejects_invalid_items() -> None:
    """QuestionPackPayload rejects mismatched choice labels and < 2 solution_steps."""
    # Invalid correct_answer 'E' when only A-D exist
    with pytest.raises(ValidationError):
        QuestionPackPayload.model_validate(
            {
                "pack_name": "bad_choice_pack",
                "questions": [
                    {
                        "subject": "AMC_MATH",
                        "grade_level": 6,
                        "topic": "Algebra",
                        "difficulty": 1,
                        "question_type": "MULTIPLE_CHOICE",
                        "prompt_latex": "What is $2 + 3$?",
                        "choices": [
                            {"label": "A", "text": "3"},
                            {"label": "B", "text": "4"},
                            {"label": "C", "text": "5"},
                            {"label": "D", "text": "6"},
                        ],
                        "correct_answer": "E",
                        "solution_steps": ["Add 2 and 3.", "Result is 5."],
                    }
                ],
            }
        )

    # Fewer than 2 solution_steps
    with pytest.raises(ValidationError):
        QuestionPackPayload.model_validate(
            {
                "pack_name": "short_steps_pack",
                "questions": [
                    {
                        "subject": "AMC_MATH",
                        "grade_level": 6,
                        "topic": "Algebra",
                        "difficulty": 1,
                        "question_type": "NUMERIC_INPUT",
                        "prompt_latex": "What is $10 - 4$?",
                        "choices": None,
                        "correct_answer": "6",
                        "solution_steps": ["Subtract 4 from 10."],
                    }
                ],
            }
        )


async def test_import_question_pack_idempotency_and_dry_run(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """dry_run=True writes nothing; running import twice skips duplicates on the second run."""
    pack = _sample_pack()

    # 1. Dry-run validates without writing to PostgreSQL
    dry_report = await import_question_pack(db_session, pack, dry_run=True)
    assert dry_report.passages_inserted == 1
    assert dry_report.questions_inserted == 1
    assert dry_report.errors == []

    p_count = await db_session.scalar(select(func.count(Passage.id)))
    q_count = await db_session.scalar(select(func.count(Question.id)))
    assert p_count == 0
    assert q_count == 0

    # 2. Real import via API
    resp1 = await client.post("/api/admin/questions/import", json=pack.model_dump())
    assert resp1.status_code == 200
    r1 = resp1.json()
    assert r1["passages_inserted"] == 1
    assert r1["questions_inserted"] == 1
    assert r1["questions_skipped"] == 0

    # 3. Second import skips duplicates
    resp2 = await client.post("/api/admin/questions/import", json=pack.model_dump())
    assert resp2.status_code == 200
    r2 = resp2.json()
    assert r2["passages_inserted"] == 0
    assert r2["passages_skipped"] == 1
    assert r2["questions_inserted"] == 0
    assert r2["questions_skipped"] == 1


class _MockStructuredGeneratorLLM:
    """Mock LLM returning one valid and one SymPy-invalid AMC_MATH question."""

    def with_structured_output(self, schema: Any) -> "_MockStructuredGeneratorLLM":
        return self

    async def ainvoke(self, messages: list[Any]) -> _GeneratedQuestionPack:
        valid_q = _GeneratedQuestionItem(
            topic="Number Theory",
            difficulty=2,
            question_type=QuestionType.MULTIPLE_CHOICE,
            prompt_latex="What is $3 \\times 4 + 5$?",
            choices=[
                ImportChoiceItem(label="A", text="$15$"),
                ImportChoiceItem(label="B", text="$17$"),
                ImportChoiceItem(label="C", text="$19$"),
                ImportChoiceItem(label="D", text="$21$"),
            ],
            correct_answer="B",
            solution_steps=["Multiply $3 \\times 4 = 12$.", "Add $5$ to get $17$."],
            sympy_verification_expr="3*4 + 5",
        )
        # Discrepancy: sympy_verification_expr evaluates to 17, but marked choice A ($15$)
        invalid_q = _GeneratedQuestionItem(
            topic="Number Theory",
            difficulty=3,
            question_type=QuestionType.MULTIPLE_CHOICE,
            prompt_latex="What is $3 \\times 4 + 5$ (flawed)?",
            choices=[
                ImportChoiceItem(label="A", text="$15$"),
                ImportChoiceItem(label="B", text="$17$"),
                ImportChoiceItem(label="C", text="$19$"),
                ImportChoiceItem(label="D", text="$21$"),
            ],
            correct_answer="A",
            solution_steps=["Multiply $3 \\times 4 = 12$.", "Add $5$."],
            sympy_verification_expr="3*4 + 5",
        )
        return _GeneratedQuestionPack(
            pack_name="mock_amc_g7_nt",
            passages=[],
            questions=[valid_q, invalid_q],
        )


async def test_sympy_verification_filters_invalid_generated_math(
    client: AsyncClient,
) -> None:
    """verify_generated_math_item rejects flawed math items and keeps SymPy-verified ones."""
    mock_llm = _MockStructuredGeneratorLLM()
    raw_pack = await mock_llm.ainvoke([])
    assert verify_generated_math_item(raw_pack.questions[0]) is True
    assert verify_generated_math_item(raw_pack.questions[1]) is False

    app.dependency_overrides[get_generator_llm_override] = lambda: mock_llm
    resp = await client.post(
        "/api/admin/questions/generate",
        json={
            "subject": "AMC_MATH",
            "grade_level": 7,
            "topic": "Number Theory",
            "count": 2,
        },
    )
    app.dependency_overrides.clear()

    assert resp.status_code == 200
    data = resp.json()
    assert len(data["questions"]) == 1
    assert data["questions"][0]["correct_answer"] == "B"
