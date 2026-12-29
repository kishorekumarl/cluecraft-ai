"""Gamification engine: XP points, daily study streaks, and achievement badges."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Question,
    QuestionAttempt,
    SessionMode,
    SessionStatus,
    Subject,
    TestSession,
    User,
    UserBadge,
)
from app.schemas.gamification_schemas import (
    BadgeInfo,
    GamificationUpdate,
    UserGamificationResponse,
)

BADGE_CATALOG: list[tuple[str, str, str]] = [
    ("FIRST_STEPS", "First Steps", "Complete your first practice or exam session."),
    ("UNASSISTED_ACE", "Unassisted Ace", "Solve 5+ questions correctly with 0 clues."),
    ("STREAK_3", "3-Day Streak", "Practice 3 consecutive days in a row."),
    (
        "FOUR_SUBJECT_EXPLORER",
        "4-Subject Explorer",
        "Answer at least 1 question in AMC Math, ELA, Science, and Social Studies.",
    ),
    (
        "AMC8_HONOR_ROLL",
        "AMC 8 Honor Roll",
        "Score 15 or higher out of 25 on a timed AMC 8 Mock Exam.",
    ),
    (
        "COMEBACK_KID",
        "Comeback Kid",
        "Master a previously missed question in Missed-Question Retry mode.",
    ),
]

_BADGE_META: dict[str, tuple[str, str]] = {
    code: (title, desc) for code, title, desc in BADGE_CATALOG
}


def compute_attempt_xp(attempt: QuestionAttempt) -> int:
    """Compute XP for a single question attempt."""
    if attempt.is_correct:
        return 15 if attempt.hints_used == 0 else 10
    return 5


def _update_daily_streak(user: User, today: date) -> None:
    if user.last_active_date == today:
        pass
    elif user.last_active_date == today - timedelta(days=1):
        user.current_streak += 1
    else:
        user.current_streak = 1

    user.longest_streak = max(user.longest_streak, user.current_streak)
    user.last_active_date = today


async def evaluate_and_award_badges(
    db: AsyncSession,
    user: User,
) -> list[BadgeInfo]:
    """Evaluate all badge criteria and persist any newly unlocked UserBadge rows."""
    existing_codes = set(
        (
            await db.scalars(
                select(UserBadge.badge_code).where(UserBadge.user_id == user.id)
            )
        ).all()
    )

    newly_unlocked: list[BadgeInfo] = []

    async def _unlock(code: str) -> None:
        if code in existing_codes:
            return
        badge = UserBadge(user_id=user.id, badge_code=code)
        db.add(badge)
        await db.flush()
        existing_codes.add(code)
        title, desc = _BADGE_META[code]
        newly_unlocked.append(
            BadgeInfo(
                badge_code=code,
                title=title,
                description=desc,
                earned=True,
                earned_at=badge.earned_at,
            )
        )

    # 1. FIRST_STEPS: Completed at least 1 test session
    if "FIRST_STEPS" not in existing_codes:
        completed_count = await db.scalar(
            select(func.count(TestSession.id)).where(
                TestSession.user_id == user.id,
                TestSession.status == SessionStatus.COMPLETED,
            )
        )
        if (completed_count or 0) >= 1:
            await _unlock("FIRST_STEPS")

    # 2. UNASSISTED_ACE: 5+ correct answers with 0 hints
    if "UNASSISTED_ACE" not in existing_codes:
        unassisted_count = await db.scalar(
            select(func.count(QuestionAttempt.id))
            .join(TestSession, QuestionAttempt.session_id == TestSession.id)
            .where(
                TestSession.user_id == user.id,
                QuestionAttempt.is_correct.is_(True),
                QuestionAttempt.hints_used == 0,
            )
        )
        if (unassisted_count or 0) >= 5:
            await _unlock("UNASSISTED_ACE")

    # 3. STREAK_3: current_streak >= 3
    if "STREAK_3" not in existing_codes and user.current_streak >= 3:
        await _unlock("STREAK_3")

    # 4. FOUR_SUBJECT_EXPLORER: >= 1 attempt in all 4 subjects
    if "FOUR_SUBJECT_EXPLORER" not in existing_codes:
        subjects_seen = set(
            (
                await db.scalars(
                    select(Question.subject)
                    .join(QuestionAttempt, QuestionAttempt.question_id == Question.id)
                    .join(TestSession, QuestionAttempt.session_id == TestSession.id)
                    .where(TestSession.user_id == user.id)
                    .distinct()
                )
            ).all()
        )
        if len(subjects_seen) >= len(Subject):
            await _unlock("FOUR_SUBJECT_EXPLORER")

    # 5. AMC8_HONOR_ROLL: >= 15 correct on a completed AMC8_MOCK session
    if "AMC8_HONOR_ROLL" not in existing_codes:
        mock_sessions = (
            await db.scalars(
                select(TestSession).where(
                    TestSession.user_id == user.id,
                    TestSession.mode == SessionMode.AMC8_MOCK,
                    TestSession.status == SessionStatus.COMPLETED,
                )
            )
        ).all()
        for ms in mock_sessions:
            correct_in_mock = await db.scalar(
                select(func.count(QuestionAttempt.id)).where(
                    QuestionAttempt.session_id == ms.id,
                    QuestionAttempt.is_correct.is_(True),
                )
            )
            if (correct_in_mock or 0) >= 15:
                await _unlock("AMC8_HONOR_ROLL")
                break

    # 6. COMEBACK_KID: >= 1 correct attempt in MISSED_REVIEW mode
    if "COMEBACK_KID" not in existing_codes:
        comeback_count = await db.scalar(
            select(func.count(QuestionAttempt.id))
            .join(TestSession, QuestionAttempt.session_id == TestSession.id)
            .where(
                TestSession.user_id == user.id,
                TestSession.mode == SessionMode.MISSED_REVIEW,
                QuestionAttempt.is_correct.is_(True),
            )
        )
        if (comeback_count or 0) >= 1:
            await _unlock("COMEBACK_KID")

    return newly_unlocked


async def award_attempt_progress(
    db: AsyncSession,
    user: User,
    attempt: QuestionAttempt | None,
    session: TestSession,
    *,
    today: date | None = None,
    extra_xp: int = 0,
) -> GamificationUpdate:
    """Award XP, update daily streak, and unlock any newly earned badges."""
    active_today = today or datetime.now(timezone.utc).date()

    xp_earned = extra_xp
    if attempt is not None:
        xp_earned += compute_attempt_xp(attempt)
    if session.status == SessionStatus.COMPLETED:
        xp_earned += 25

    user.xp_points += xp_earned
    _update_daily_streak(user, active_today)
    await db.flush()

    newly_unlocked = await evaluate_and_award_badges(db, user)

    return GamificationUpdate(
        xp_earned=xp_earned,
        total_xp=user.xp_points,
        current_streak=user.current_streak,
        newly_unlocked_badges=newly_unlocked,
    )


async def get_user_gamification(
    db: AsyncSession, user_id: uuid.UUID
) -> UserGamificationResponse:
    """Return XP, level, streak stats, and all earned + locked badges for a student."""
    user = await db.scalar(select(User).where(User.id == user_id))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User {user_id} not found.",
        )

    earned_rows = (
        await db.scalars(
            select(UserBadge).where(UserBadge.user_id == user.id)
        )
    ).all()
    earned_map = {b.badge_code: b.earned_at for b in earned_rows}

    badges: list[BadgeInfo] = []
    for code, title, desc in BADGE_CATALOG:
        earned_at = earned_map.get(code)
        badges.append(
            BadgeInfo(
                badge_code=code,
                title=title,
                description=desc,
                earned=earned_at is not None,
                earned_at=earned_at,
            )
        )

    total_xp = user.xp_points
    level = total_xp // 100 + 1
    xp_into_level = total_xp % 100

    return UserGamificationResponse(
        user_id=user.id,
        total_xp=total_xp,
        level=level,
        xp_into_level=xp_into_level,
        xp_for_next_level=100,
        current_streak=user.current_streak,
        longest_streak=user.longest_streak,
        last_active_date=user.last_active_date,
        badges=badges,
    )
