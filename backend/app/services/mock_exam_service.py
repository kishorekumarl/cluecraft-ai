"""Business logic for Timed AMC 8 Mock Exam Mode."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Question,
    QuestionAttempt,
    SessionMode,
    SessionStatus,
    Subject,
    TestSession,
    User,
)
from app.schemas.mock_exam_schemas import (
    MockExamAnswerPatchRequest,
    MockExamQuestionItem,
    MockExamResultResponse,
    MockExamReviewItem,
    MockExamSavedAnswer,
    MockExamStateResponse,
    MockExamTopicBreakdown,
)
from app.services.gamification_service import award_attempt_progress
from app.services.grader import get_grader

MOCK_EXAM_TIME_LIMIT_SECONDS = 2400  # 40 minutes
MOCK_EXAM_GRACE_SECONDS = 5
MOCK_EXAM_TARGET_COUNT = 25


async def _select_amc8_questions(db: AsyncSession) -> list[Question]:
    """Select up to 25 distinct AMC_MATH questions ordered by AMC 8 difficulty curve."""
    all_math = list(
        (
            await db.scalars(
                select(Question)
                .where(Question.subject == Subject.AMC_MATH)
                .order_by(Question.difficulty.asc(), Question.id.asc())
            )
        ).all()
    )
    if not all_math:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No AMC_MATH questions available in the database.",
        )

    easy = [q for q in all_math if q.difficulty in (1, 2)]
    medium = [q for q in all_math if q.difficulty == 3]
    hard = [q for q in all_math if q.difficulty in (4, 5)]

    selected: list[Question] = []
    selected_ids: set[uuid.UUID] = set()

    for bucket, target in ((easy, 8), (medium, 9), (hard, 8)):
        for q in bucket[:target]:
            if q.id not in selected_ids:
                selected.append(q)
                selected_ids.add(q.id)

    # Fill any remaining slots up to 25 from remaining distinct AMC_MATH items
    if len(selected) < MOCK_EXAM_TARGET_COUNT:
        for q in all_math:
            if q.id not in selected_ids:
                selected.append(q)
                selected_ids.add(q.id)
            if len(selected) >= MOCK_EXAM_TARGET_COUNT:
                break

    selected.sort(key=lambda q: (q.difficulty, str(q.id)))
    return selected


def _build_question_items(questions: list[Question]) -> list[MockExamQuestionItem]:
    return [
        MockExamQuestionItem(
            question_number=idx,
            question_id=q.id,
            subject=q.subject,
            grade_level=q.grade_level,
            topic=q.topic,
            difficulty=q.difficulty,
            question_type=q.question_type,
            prompt_latex=q.prompt_latex,
            choices=q.choices,
        )
        for idx, q in enumerate(questions, start=1)
    ]


async def start_mock_exam(
    db: AsyncSession, user_id: uuid.UUID
) -> MockExamStateResponse:
    """Create a 40-minute AMC8_MOCK TestSession with locked question_order."""
    user = await db.scalar(select(User).where(User.id == user_id))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User {user_id} not found.",
        )

    questions = await _select_amc8_questions(db)
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=MOCK_EXAM_TIME_LIMIT_SECONDS)

    session = TestSession(
        user_id=user.id,
        subject=Subject.AMC_MATH,
        mode=SessionMode.AMC8_MOCK,
        current_difficulty=3,
        status=SessionStatus.IN_PROGRESS,
        started_at=now,
        time_limit_seconds=MOCK_EXAM_TIME_LIMIT_SECONDS,
        expires_at=expires_at,
        question_order=[str(q.id) for q in questions],
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    return MockExamStateResponse(
        session_id=session.id,
        expires_at=expires_at,
        server_now=now,
        questions=_build_question_items(questions),
        saved_answers={},
    )


async def get_mock_exam_state(
    db: AsyncSession, session_id: uuid.UUID
) -> MockExamStateResponse:
    """Fetch an existing AMC8_MOCK session state for browser reload recovery."""
    session = await db.scalar(
        select(TestSession).where(TestSession.id == session_id)
    )
    if session is None or session.mode != SessionMode.AMC8_MOCK:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mock exam session {session_id} not found.",
        )

    order_ids = [uuid.UUID(qid) for qid in (session.question_order or [])]
    q_rows = (
        await db.scalars(select(Question).where(Question.id.in_(order_ids)))
    ).all()
    q_map = {q.id: q for q in q_rows}
    ordered_questions = [q_map[qid] for qid in order_ids if qid in q_map]

    attempts = (
        await db.scalars(
            select(QuestionAttempt).where(QuestionAttempt.session_id == session.id)
        )
    ).all()
    saved_answers = {
        str(a.question_id): MockExamSavedAnswer(
            student_answer=a.student_answer,
            is_flagged=a.is_flagged,
        )
        for a in attempts
    }

    now = datetime.now(timezone.utc)
    return MockExamStateResponse(
        session_id=session.id,
        expires_at=session.expires_at or now,
        server_now=now,
        questions=_build_question_items(ordered_questions),
        saved_answers=saved_answers,
    )


async def save_mock_exam_answer(
    db: AsyncSession,
    session_id: uuid.UUID,
    payload: MockExamAnswerPatchRequest,
) -> MockExamSavedAnswer:
    """Auto-save an individual answer or flag while the mock exam is active."""
    session = await db.scalar(
        select(TestSession).where(TestSession.id == session_id)
    )
    if session is None or session.mode != SessionMode.AMC8_MOCK:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mock exam session {session_id} not found.",
        )

    if session.status == SessionStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mock exam is already completed.",
        )

    now = datetime.now(timezone.utc)
    if session.expires_at and now > session.expires_at + timedelta(
        seconds=MOCK_EXAM_GRACE_SECONDS
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mock exam time has expired.",
        )

    attempt = await db.scalar(
        select(QuestionAttempt).where(
            QuestionAttempt.session_id == session.id,
            QuestionAttempt.question_id == payload.question_id,
        )
    )
    if attempt is None:
        attempt = QuestionAttempt(
            session_id=session.id,
            question_id=payload.question_id,
            student_answer=payload.student_answer or "",
            is_correct=False,
            is_flagged=bool(payload.is_flagged) if payload.is_flagged is not None else False,
        )
        db.add(attempt)
    else:
        if payload.student_answer is not None:
            attempt.student_answer = payload.student_answer
        if payload.is_flagged is not None:
            attempt.is_flagged = payload.is_flagged

    await db.commit()
    return MockExamSavedAnswer(
        student_answer=attempt.student_answer,
        is_flagged=attempt.is_flagged,
    )


async def submit_mock_exam(
    db: AsyncSession, session_id: uuid.UUID
) -> MockExamResultResponse:
    """Score all questions in the mock exam (+1 correct, 0 wrong/blank) and mark COMPLETED."""
    session = await db.scalar(
        select(TestSession).where(TestSession.id == session_id)
    )
    if session is None or session.mode != SessionMode.AMC8_MOCK:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mock exam session {session_id} not found.",
        )

    order_ids = [uuid.UUID(qid) for qid in (session.question_order or [])]
    q_rows = (
        await db.scalars(select(Question).where(Question.id.in_(order_ids)))
    ).all()
    q_map = {q.id: q for q in q_rows}
    ordered_questions = [q_map[qid] for qid in order_ids if qid in q_map]

    attempts = (
        await db.scalars(
            select(QuestionAttempt).where(QuestionAttempt.session_id == session.id)
        )
    ).all()
    attempt_map = {a.question_id: a for a in attempts}

    grader = get_grader(Subject.AMC_MATH)
    now = datetime.now(timezone.utc)

    total_score = 0
    answered_count = 0
    blank_count = 0
    topic_stats: dict[str, dict[str, int]] = defaultdict(
        lambda: {"total": 0, "correct": 0}
    )
    review_items: list[MockExamReviewItem] = []

    for idx, q in enumerate(ordered_questions, start=1):
        attempt = attempt_map.get(q.id)
        raw_answer = attempt.student_answer.strip() if attempt else ""
        is_flagged = attempt.is_flagged if attempt else False

        if raw_answer:
            answered_count += 1
            is_correct = grader.grade(q, raw_answer)
        else:
            blank_count += 1
            is_correct = False

        if is_correct:
            total_score += 1

        if attempt is None:
            attempt = QuestionAttempt(
                session_id=session.id,
                question_id=q.id,
                student_answer="",
                is_correct=is_correct,
                is_flagged=False,
            )
            db.add(attempt)
        else:
            attempt.is_correct = is_correct

        topic_stats[q.topic]["total"] += 1
        if is_correct:
            topic_stats[q.topic]["correct"] += 1

        review_items.append(
            MockExamReviewItem(
                question_number=idx,
                question_id=q.id,
                topic=q.topic,
                difficulty=q.difficulty,
                question_type=q.question_type,
                prompt_latex=q.prompt_latex,
                choices=q.choices,
                student_answer=raw_answer,
                correct_answer=q.correct_answer,
                is_correct=is_correct,
                is_flagged=is_flagged,
                solution_steps=q.solution_steps,
            )
        )

    if session.status != SessionStatus.COMPLETED:
        session.status = SessionStatus.COMPLETED
        session.completed_at = now

    await db.commit()

    end_time = session.completed_at or now
    time_taken_seconds = max(0, int((end_time - session.started_at).total_seconds()))
    if session.time_limit_seconds:
        time_taken_seconds = min(time_taken_seconds, session.time_limit_seconds)

    topic_breakdown = [
        MockExamTopicBreakdown(
            topic=topic,
            total=stats["total"],
            correct=stats["correct"],
            accuracy=round(stats["correct"] / stats["total"], 4)
            if stats["total"] > 0
            else 0.0,
        )
        for topic, stats in sorted(topic_stats.items())
    ]

    user = await db.scalar(select(User).where(User.id == session.user_id))
    gamification = None
    if user is not None:
        mock_xp = total_score * 15 + (answered_count - total_score) * 5
        gamification = await award_attempt_progress(
            db, user, None, session, extra_xp=mock_xp
        )
        await db.commit()

    return MockExamResultResponse(
        session_id=session.id,
        total_score=total_score,
        max_score=len(ordered_questions),
        answered_count=answered_count,
        blank_count=blank_count,
        time_taken_seconds=time_taken_seconds,
        topic_breakdown=topic_breakdown,
        review_items=review_items,
        gamification=gamification,
    )
