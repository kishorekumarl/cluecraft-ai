"""Adaptive question selection and difficulty adjustment service."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.db.models import (
    Question,
    QuestionAttempt,
    SessionMode,
    Subject,
    TestSession,
    User,
)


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


async def get_unmastered_missed_question_ids(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> list[uuid.UUID]:
    """Return distinct question_ids where the user's latest attempt was incorrect."""
    rows = (
        await db.execute(
            select(
                QuestionAttempt.question_id,
                QuestionAttempt.is_correct,
            )
            .join(TestSession, QuestionAttempt.session_id == TestSession.id)
            .where(TestSession.user_id == user_id)
            .order_by(QuestionAttempt.created_at.asc())
        )
    ).all()

    latest_status: dict[uuid.UUID, bool] = {}
    for q_id, is_correct in rows:
        latest_status[q_id] = is_correct

    return [q_id for q_id, is_correct in latest_status.items() if not is_correct]


async def _pull_missed_review_question(
    db: AsyncSession,
    session: TestSession,
    answered_ids: list[uuid.UUID],
) -> Question | None:
    if len(answered_ids) >= 10:
        return None

    missed_ids = await get_unmastered_missed_question_ids(db, session.user_id)
    remaining_ids = [qid for qid in missed_ids if qid not in set(answered_ids)]
    if not remaining_ids:
        return None

    # Prioritize missed questions in session.subject, then any subject.
    same_subject_q = await db.scalar(
        select(Question)
        .options(joinedload(Question.passage))
        .where(
            Question.id.in_(remaining_ids),
            Question.subject == session.subject,
        )
        .order_by(Question.difficulty.asc(), Question.id.asc())
        .limit(1)
    )
    if same_subject_q is not None:
        return same_subject_q

    return await db.scalar(
        select(Question)
        .options(joinedload(Question.passage))
        .where(Question.id.in_(remaining_ids))
        .order_by(Question.difficulty.asc(), Question.id.asc())
        .limit(1)
    )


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

    answered_ids = list(
        (
            await db.scalars(
                select(QuestionAttempt.question_id).where(
                    QuestionAttempt.session_id == session.id
                )
            )
        ).all()
    )

    if session.mode == SessionMode.MISSED_REVIEW:
        return await _pull_missed_review_question(db, session, answered_ids)

    target_difficulty = compute_target_difficulty(
        grade_level=user.grade_level,
        current_difficulty=session.current_difficulty,
        last_attempt=last_attempt,
    )
    session.current_difficulty = target_difficulty

    effective_topic = topic_filter or session.topic_filter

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
        topic: str | None = None,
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
        if topic:
            stmt = stmt.where(Question.topic == topic)
        if passage_id is not None:
            stmt = stmt.where(Question.passage_id == passage_id)

        stmt = stmt.order_by(
            func.abs(Question.difficulty - target_difficulty),
            Question.difficulty.asc(),
            Question.id.asc(),
        ).limit(1)
        return await db.scalar(stmt)

    # 1. If topic_filter is set, exhaust all matching topic questions first.
    if effective_topic:
        topic_exact_grade = await _query_candidate(
            grade_levels=[user.grade_level],
            topic=effective_topic,
        )
        if topic_exact_grade is not None:
            return topic_exact_grade

        topic_any_grade = await _query_candidate(
            grade_levels=[6, 7, 8],
            topic=effective_topic,
        )
        if topic_any_grade is not None:
            return topic_any_grade

    # 2. For ELA, prioritize remaining unanswered questions from the current passage.
    if session.subject == Subject.ELA and current_passage_id is not None:
        same_passage_q = await _query_candidate(
            grade_levels=[user.grade_level],
            passage_id=current_passage_id,
        )
        if same_passage_q is not None:
            return same_passage_q

    # 3. Exact grade_level match (closest difficulty to target_difficulty).
    exact_grade_q = await _query_candidate(grade_levels=[user.grade_level])
    if exact_grade_q is not None:
        return exact_grade_q

    # 4. Fallback to grade_level +/- 1 within [6, 8].
    fallback_grades = [
        g for g in (user.grade_level - 1, user.grade_level + 1) if g in (6, 7, 8)
    ]
    if fallback_grades:
        return await _query_candidate(grade_levels=fallback_grades)

    return None
