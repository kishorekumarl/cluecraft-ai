"""Adaptive question selection and difficulty adjustment service."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.db.models import Question, QuestionAttempt, Subject, TestSession, User


def compute_target_difficulty(
    *,
    grade_level: int,
    current_difficulty: int,
    last_attempt: QuestionAttempt | None,
) -> int:
    """Compute the next target difficulty (1-5) from the student's last attempt."""
    if last_attempt is None:
        return 2 if grade_level == 6 else 3

    if last_attempt.is_correct:
        if last_attempt.hints_used == 0:
            return min(5, current_difficulty + 1)
        return current_difficulty

    return max(1, current_difficulty - 1)


async def pull_next_question(
    db: AsyncSession,
    session: TestSession,
    last_attempt: QuestionAttempt | None = None,
    *,
    topic_filter: str | None = None,
) -> Question | None:
    """Select the next adaptive question for a session and update session.current_difficulty."""
    user = await db.scalar(select(User).where(User.id == session.user_id))
    if user is None:
        raise ValueError(f"User {session.user_id} not found for session {session.id}")

    target_difficulty = compute_target_difficulty(
        grade_level=user.grade_level,
        current_difficulty=session.current_difficulty,
        last_attempt=last_attempt,
    )
    session.current_difficulty = target_difficulty

    answered_ids = list(
        (
            await db.scalars(
                select(QuestionAttempt.question_id).where(
                    QuestionAttempt.session_id == session.id
                )
            )
        ).all()
    )

    current_passage_id: uuid.UUID | None = None
    if session.subject == Subject.ELA and last_attempt is not None:
        current_passage_id = await db.scalar(
            select(Question.passage_id).where(
                Question.id == last_attempt.question_id
            )
        )

    async def _query_candidate(
        *,
        grade_levels: list[int],
        passage_id: uuid.UUID | None = None,
    ) -> Question | None:
        stmt = (
            select(Question)
            .options(joinedload(Question.passage))
            .where(
                Question.subject == session.subject,
                Question.grade_level.in_(grade_levels),
            )
        )
        if answered_ids:
            stmt = stmt.where(Question.id.notin_(answered_ids))
        if topic_filter:
            stmt = stmt.where(Question.topic == topic_filter)
        if passage_id is not None:
            stmt = stmt.where(Question.passage_id == passage_id)

        stmt = stmt.order_by(
            func.abs(Question.difficulty - target_difficulty),
            Question.difficulty.asc(),
            Question.id.asc(),
        ).limit(1)
        return await db.scalar(stmt)

    # 1. For ELA, prioritize remaining unanswered questions from the current passage.
    if session.subject == Subject.ELA and current_passage_id is not None:
        same_passage_q = await _query_candidate(
            grade_levels=[user.grade_level],
            passage_id=current_passage_id,
        )
        if same_passage_q is not None:
            return same_passage_q

    # 2. Exact grade_level match (closest difficulty to target_difficulty).
    exact_grade_q = await _query_candidate(grade_levels=[user.grade_level])
    if exact_grade_q is not None:
        return exact_grade_q

    # 3. Fallback to grade_level +/- 1 within [6, 8].
    fallback_grades = [
        g for g in (user.grade_level - 1, user.grade_level + 1) if g in (6, 7, 8)
    ]
    if fallback_grades:
        return await _query_candidate(grade_levels=fallback_grades)

    return None
