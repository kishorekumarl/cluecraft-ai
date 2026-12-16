"""Verification tests for PostgreSQL schema, constraints, and idempotent seeder."""

from __future__ import annotations

import os
import uuid
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from sqlalchemy import func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import joinedload

from app.db.models import (
    Base,
    Passage,
    Question,
    QuestionAttempt,
    QuestionType,
    SessionMode,
    SessionStatus,
    Subject,
    TestSession,
    TutorMessage,
    TutorRole,
    User,
)
from app.db.session import normalize_async_database_url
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


async def test_all_tables_and_foreign_keys_work_cleanly(
    db_engine: AsyncEngine, db_session: AsyncSession
) -> None:
    """Verify all required tables exist, relationships work, and FK/check constraints enforce integrity."""
    async with db_engine.connect() as conn:
        table_names = await conn.run_sync(
            lambda sync_conn: set(inspect(sync_conn).get_table_names())
        )

    expected_tables = {
        "users",
        "passages",
        "questions",
        "test_sessions",
        "question_attempts",
        "tutor_messages",
    }
    assert expected_tables.issubset(table_names)

    # Create full relational graph: User -> TestSession -> QuestionAttempt & TutorMessage -> Question -> Passage
    user = User(
        email="student@cluecraft.edu",
        full_name="Alex Rivera",
        grade_level=7,
    )
    passage = Passage(
        title="Sample Passage",
        content="A concise reading passage used to verify relational integrity.",
        grade_level=7,
        lexile_band="980L",
    )
    db_session.add_all([user, passage])
    await db_session.flush()

    question = Question(
        subject=Subject.ELA,
        grade_level=7,
        topic="Reading Comprehension",
        difficulty=3,
        question_type=QuestionType.MULTIPLE_CHOICE,
        passage_id=passage.id,
        prompt_latex="What is the central idea of the sample passage?",
        choices=[
            {"label": "A", "text": "Option A"},
            {"label": "B", "text": "Option B"},
        ],
        correct_answer="A",
        solution_steps=["Step 1", "Step 2", "Step 3"],
    )
    test_session = TestSession(
        user_id=user.id,
        subject=Subject.ELA,
        mode=SessionMode.PRACTICE,
        current_difficulty=3,
        status=SessionStatus.IN_PROGRESS,
    )
    db_session.add_all([question, test_session])
    await db_session.flush()

    attempt = QuestionAttempt(
        session_id=test_session.id,
        question_id=question.id,
        student_answer="A",
        is_correct=True,
        hints_used=1,
        time_spent_seconds=42,
    )
    tutor_msg = TutorMessage(
        session_id=test_session.id,
        question_id=question.id,
        role=TutorRole.ASSISTANT,
        content="Look closely at the opening sentence.",
        hint_level=1,
    )
    db_session.add_all([attempt, tutor_msg])
    await db_session.commit()

    # Verify FK constraint rejects bogus session_id on QuestionAttempt
    bad_attempt = QuestionAttempt(
        session_id=uuid.uuid4(),
        question_id=question.id,
        student_answer="A",
        is_correct=False,
    )
    db_session.add(bad_attempt)
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()

    # Verify FK constraint rejects bogus passage_id on Question
    bad_question = Question(
        subject=Subject.ELA,
        grade_level=7,
        topic="Grammar",
        difficulty=2,
        question_type=QuestionType.MULTIPLE_CHOICE,
        passage_id=uuid.uuid4(),
        prompt_latex="Broken FK question",
        choices=[{"label": "A", "text": "One"}, {"label": "B", "text": "Two"}],
        correct_answer="A",
        solution_steps=["Step 1"],
    )
    db_session.add(bad_question)
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()

    # Verify CheckConstraint rejects out-of-range difficulty
    invalid_difficulty_q = Question(
        subject=Subject.AMC_MATH,
        grade_level=8,
        topic="Algebra",
        difficulty=6,
        question_type=QuestionType.NUMERIC_INPUT,
        prompt_latex="Solve $x + 1 = 2$.",
        choices=None,
        correct_answer="1",
        solution_steps=["Subtract 1."],
    )
    db_session.add(invalid_difficulty_q)
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()


async def test_seed_questions_is_idempotent(db_session: AsyncSession) -> None:
    """Running seed_database twice creates expected counts on first run and zero duplicates on second."""
    first = await seed_database(db_session)
    assert first.users_created == 3
    assert first.passages_created == 4
    assert first.questions_created == 35
    assert first.total_users == 3
    assert first.total_passages == 4
    assert first.total_questions == 35

    second = await seed_database(db_session)
    assert second.users_created == 0
    assert second.passages_created == 0
    assert second.questions_created == 0
    assert second.total_users == 3
    assert second.total_passages == 4
    assert second.total_questions == 35

    # Verify exact breakdown in DB
    user_grades = set(
        (await db_session.scalars(select(User.grade_level))).all()
    )
    assert user_grades == {6, 7, 8}

    math_questions = (
        await db_session.scalars(
            select(Question).where(Question.subject == Subject.AMC_MATH)
        )
    ).all()
    assert len(math_questions) == 15
    assert {q.grade_level for q in math_questions} == {6, 7, 8}
    assert {q.difficulty for q in math_questions} == {1, 2, 3, 4, 5}
    assert {q.topic for q in math_questions} == {
        "Number Theory",
        "Algebra",
        "Geometry",
        "Combinatorics",
    }
    for q in math_questions:
        assert "$" in q.prompt_latex
        assert len(q.solution_steps) == 3

    ela_count = await db_session.scalar(
        select(func.count(Question.id)).where(Question.subject == Subject.ELA)
    )
    assert ela_count == 10


async def test_query_questions_by_subject_grade_difficulty_with_joined_passage(
    db_session: AsyncSession,
) -> None:
    """Querying by (subject, grade_level, difficulty) returns expected questions and joined ELA Passage."""
    await seed_database(db_session)

    # AMC Math lookup for Grade 8, Difficulty 5
    math_stmt = select(Question).where(
        Question.subject == Subject.AMC_MATH,
        Question.grade_level == 8,
        Question.difficulty == 5,
    )
    math_results = (await db_session.scalars(math_stmt)).all()
    assert len(math_results) == 1
    assert math_results[0].topic == "Geometry"
    assert math_results[0].question_type == QuestionType.NUMERIC_INPUT
    assert math_results[0].correct_answer == "27"
    assert math_results[0].passage_id is None

    # ELA lookup across Grade 6 and Grade 8 with joined Passage
    for grade, expected_title in [
        (6, "Cities Without Sunlight: Life Around Hydrothermal Vents"),
        (8, "The Brass Chronometer"),
    ]:
        ela_stmt = (
            select(Question)
            .options(joinedload(Question.passage))
            .where(
                Question.subject == Subject.ELA,
                Question.grade_level == grade,
                Question.difficulty == 3,
            )
        )
        ela_results = (await db_session.scalars(ela_stmt)).all()
        assert len(ela_results) == 1
        question = ela_results[0]
        assert question.passage is not None
        assert question.passage.title == expected_title
        assert question.passage.grade_level == grade
        assert len(question.solution_steps) == 3
