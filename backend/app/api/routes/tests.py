"""FastAPI routes for adaptive test sessions, submissions, and analytics."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.db.models import (
    Question,
    QuestionAttempt,
    SessionStatus,
    TestSession,
    User,
)
from app.db.schemas import UserRead
from app.db.session import get_db
from app.schemas.test_schemas import (
    PassageSummary,
    QuestionResponse,
    SessionProgress,
    SessionSummaryResponse,
    StartSessionRequest,
    SubmitAnswerRequest,
    SubmitAnswerResponse,
    TopicAccuracy,
)
from app.services.gamification_service import (
    award_attempt_progress,
    compute_attempt_xp,
)
from app.services.grader import get_grader
from app.services.question_puller import compute_target_difficulty, pull_next_question

router = APIRouter(prefix="/api/tests", tags=["tests"])

MAX_SESSION_QUESTIONS = 10


def _build_question_response(
    *,
    session: TestSession,
    question: Question,
    answered_count: int,
    correct_count: int,
) -> QuestionResponse:
    passage_summary = (
        PassageSummary(
            id=question.passage.id,
            title=question.passage.title,
            content=question.passage.content,
        )
        if question.passage is not None
        else None
    )
    return QuestionResponse(
        session_id=session.id,
        question_id=question.id,
        subject=question.subject,
        grade_level=question.grade_level,
        topic=question.topic,
        difficulty=question.difficulty,
        question_type=question.question_type,
        prompt_latex=question.prompt_latex,
        choices=question.choices,
        passage=passage_summary,
        session_progress=SessionProgress(
            answered_count=answered_count,
            correct_count=correct_count,
            current_difficulty=session.current_difficulty,
        ),
        mode=session.mode,
        topic_filter=session.topic_filter,
    )


@router.get("/users", response_model=list[UserRead])
async def list_demo_users(
    db: AsyncSession = Depends(get_db),
) -> list[UserRead]:
    """Return available student profiles ordered by grade level."""
    users = (
        await db.scalars(select(User).order_by(User.grade_level.asc(), User.full_name.asc()))
    ).all()
    return [UserRead.model_validate(u) for u in users]


@router.post(
    "/sessions",
    response_model=QuestionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def start_test_session(
    payload: StartSessionRequest,
    db: AsyncSession = Depends(get_db),
) -> QuestionResponse:
    """Create a new TestSession and return the first adaptive question."""
    user = await db.scalar(select(User).where(User.id == payload.user_id))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User {payload.user_id} not found.",
        )

    initial_difficulty = 2 if user.grade_level == 6 else 3
    session = TestSession(
        user_id=user.id,
        subject=payload.subject,
        mode=payload.mode,
        current_difficulty=initial_difficulty,
        status=SessionStatus.IN_PROGRESS,
        topic_filter=payload.topic_filter,
    )
    db.add(session)
    await db.flush()

    first_question = await pull_next_question(
        db,
        session,
        last_attempt=None,
        topic_filter=payload.topic_filter,
    )
    if first_question is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No matching questions available for this session.",
        )

    await db.commit()
    await db.refresh(session)

    return _build_question_response(
        session=session,
        question=first_question,
        answered_count=0,
        correct_count=0,
    )


@router.post("/submit", response_model=SubmitAnswerResponse)
async def submit_answer(
    payload: SubmitAnswerRequest,
    db: AsyncSession = Depends(get_db),
) -> SubmitAnswerResponse:
    """Grade a student's answer, record the attempt, and return the next adaptive question."""
    session = await db.scalar(
        select(TestSession).where(TestSession.id == payload.session_id)
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"TestSession {payload.session_id} not found.",
        )
    if session.status == SessionStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="TestSession is already completed.",
        )

    question = await db.scalar(
        select(Question).where(Question.id == payload.question_id)
    )
    if question is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Question {payload.question_id} not found.",
        )

    user = await db.scalar(select(User).where(User.id == session.user_id))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User {session.user_id} not found.",
        )

    grader = get_grader(session.subject)
    is_correct = grader.grade(question, payload.student_answer)

    attempt = QuestionAttempt(
        session_id=session.id,
        question_id=question.id,
        student_answer=payload.student_answer,
        is_correct=is_correct,
        hints_used=payload.hints_used,
        time_spent_seconds=payload.time_spent_seconds,
    )
    db.add(attempt)
    await db.flush()

    attempts = (
        await db.scalars(
            select(QuestionAttempt).where(QuestionAttempt.session_id == session.id)
        )
    ).all()
    answered_count = len(attempts)
    correct_count = sum(1 for a in attempts if a.is_correct)

    next_question_response: QuestionResponse | None = None
    if answered_count >= MAX_SESSION_QUESTIONS:
        session.current_difficulty = compute_target_difficulty(
            grade_level=user.grade_level,
            current_difficulty=session.current_difficulty,
            last_attempt=attempt,
        )
        session.status = SessionStatus.COMPLETED
        session.completed_at = datetime.now(timezone.utc)
    else:
        next_q = await pull_next_question(db, session, last_attempt=attempt)
        if next_q is None:
            session.status = SessionStatus.COMPLETED
            session.completed_at = datetime.now(timezone.utc)
        else:
            next_question_response = _build_question_response(
                session=session,
                question=next_q,
                answered_count=answered_count,
                correct_count=correct_count,
            )

    gamification = await award_attempt_progress(db, user, attempt, session)
    await db.commit()

    explanation = question.solution_steps[0] if question.solution_steps else ""
    return SubmitAnswerResponse(
        is_correct=is_correct,
        correct_answer=question.correct_answer,
        explanation=explanation,
        updated_difficulty=session.current_difficulty,
        next_question=next_question_response,
        gamification=gamification,
    )


@router.get("/sessions/{session_id}/summary", response_model=SessionSummaryResponse)
async def get_session_summary(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> SessionSummaryResponse:
    """Return accuracy, topic breakdown, average difficulty, and hints used for a session."""
    session = await db.scalar(
        select(TestSession).where(TestSession.id == session_id)
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"TestSession {session_id} not found.",
        )

    attempts = (
        await db.scalars(
            select(QuestionAttempt)
            .options(joinedload(QuestionAttempt.question))
            .where(QuestionAttempt.session_id == session.id)
        )
    ).all()

    total_answered = len(attempts)
    total_correct = sum(1 for a in attempts if a.is_correct)
    overall_accuracy = (
        round(total_correct / total_answered, 4) if total_answered > 0 else 0.0
    )
    average_difficulty = (
        round(sum(a.question.difficulty for a in attempts) / total_answered, 4)
        if total_answered > 0
        else 0.0
    )
    total_hints_used = sum(a.hints_used for a in attempts)

    topic_stats: dict[str, dict[str, int]] = defaultdict(
        lambda: {"answered": 0, "correct": 0}
    )
    for attempt in attempts:
        topic = attempt.question.topic
        topic_stats[topic]["answered"] += 1
        if attempt.is_correct:
            topic_stats[topic]["correct"] += 1

    accuracy_by_topic = [
        TopicAccuracy(
            topic=topic,
            answered=stats["answered"],
            correct=stats["correct"],
            accuracy=round(stats["correct"] / stats["answered"], 4),
        )
        for topic, stats in sorted(topic_stats.items())
    ]

    return SessionSummaryResponse(
        session_id=session.id,
        subject=session.subject,
        mode=session.mode,
        status=session.status,
        total_answered=total_answered,
        total_correct=total_correct,
        overall_accuracy=overall_accuracy,
        accuracy_by_topic=accuracy_by_topic,
        average_difficulty=average_difficulty,
        total_hints_used=total_hints_used,
    )
