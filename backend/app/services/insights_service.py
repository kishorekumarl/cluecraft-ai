"""Analytics service for Parent & Teacher Insights & CSV export."""

from __future__ import annotations

import uuid
from collections import defaultdict

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import (
    QuestionAttempt,
    SessionMode,
    SessionStatus,
    Subject,
    TestSession,
    User,
)
from app.schemas.insights_schemas import (
    HintDistributionItem,
    StudentInsightsResponse,
    SubjectBreakdownItem,
    SubjectStatusLabel,
    TopicDiagnosticItem,
    TopicMasteryTier,
)

_HINT_LABELS: dict[int, str] = {
    0: "Independent",
    1: "Clue 1: Nudge",
    2: "Clue 2: First Step",
    3: "Clue 3: Worked Example",
}

_SUBJECT_LABELS: dict[Subject, str] = {
    Subject.AMC_MATH: "AMC Math",
    Subject.ELA: "ELA",
    Subject.SCIENCE: "Science",
    Subject.SOCIAL_STUDIES: "Social Studies",
}


def _subject_status_label(attempted: int, accuracy_pct: float) -> SubjectStatusLabel:
    if attempted == 0:
        return "Not Started"
    if accuracy_pct >= 80.0:
        return "Strong"
    if accuracy_pct >= 60.0:
        return "Developing"
    return "Needs Focus"


def _topic_mastery_tier(accuracy_pct: float) -> TopicMasteryTier:
    if accuracy_pct >= 80.0:
        return "Mastered"
    if accuracy_pct >= 60.0:
        return "Practicing"
    return "Priority Focus"


async def _load_user_and_sessions(
    db: AsyncSession, user_id: uuid.UUID
) -> tuple[User, list[TestSession]]:
    user = await db.scalar(select(User).where(User.id == user_id))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User {user_id} not found.",
        )

    sessions = (
        await db.scalars(
            select(TestSession)
            .options(
                selectinload(TestSession.attempts).selectinload(
                    QuestionAttempt.question
                )
            )
            .where(TestSession.user_id == user.id)
            .order_by(TestSession.started_at.desc())
        )
    ).all()
    return user, list(sessions)


async def build_student_insights(
    db: AsyncSession, user_id: uuid.UUID
) -> StudentInsightsResponse:
    """Compute overall KPIs, subject mastery, topic diagnostics, clue usage, and recommendations."""
    user, sessions = await _load_user_and_sessions(db, user_id)

    all_attempts: list[QuestionAttempt] = [
        attempt for session in sessions for attempt in session.attempts
    ]

    total_answered = len(all_attempts)
    total_correct = sum(1 for a in all_attempts if a.is_correct)
    unassisted_correct_total = sum(
        1 for a in all_attempts if a.is_correct and a.hints_used == 0
    )
    total_time = sum(a.time_spent_seconds for a in all_attempts)

    overall_accuracy_pct = (
        round((total_correct / total_answered) * 100, 1) if total_answered > 0 else 0.0
    )
    unassisted_solve_rate_pct = (
        round((unassisted_correct_total / total_correct) * 100, 1)
        if total_correct > 0
        else 0.0
    )
    avg_time_per_question_seconds = (
        round(total_time / total_answered, 1) if total_answered > 0 else 0.0
    )

    mock_scores = [
        sum(1 for a in s.attempts if a.is_correct)
        for s in sessions
        if s.mode == SessionMode.AMC8_MOCK and s.status == SessionStatus.COMPLETED
    ]
    mock_exam_best_score = max(mock_scores) if mock_scores else None

    # Subject breakdown
    subject_attempts: dict[Subject, list[QuestionAttempt]] = defaultdict(list)
    subject_peak_diff: dict[Subject, int] = {subj: 0 for subj in Subject}

    for s in sessions:
        if s.current_difficulty > subject_peak_diff[s.subject]:
            subject_peak_diff[s.subject] = s.current_difficulty

    for a in all_attempts:
        subj = a.question.subject
        subject_attempts[subj].append(a)
        if a.question.difficulty > subject_peak_diff[subj]:
            subject_peak_diff[subj] = a.question.difficulty

    subject_breakdown: list[SubjectBreakdownItem] = []
    for subj in Subject:
        attempts = subject_attempts[subj]
        attempted_count = len(attempts)
        correct_count = sum(1 for a in attempts if a.is_correct)
        accuracy_pct = (
            round((correct_count / attempted_count) * 100, 1)
            if attempted_count > 0
            else 0.0
        )
        avg_hints = (
            round(sum(a.hints_used for a in attempts) / attempted_count, 2)
            if attempted_count > 0
            else 0.0
        )
        subject_breakdown.append(
            SubjectBreakdownItem(
                subject=subj,
                attempted_count=attempted_count,
                correct_count=correct_count,
                accuracy_pct=accuracy_pct,
                peak_difficulty=subject_peak_diff[subj],
                avg_hints_used=avg_hints,
                status_label=_subject_status_label(attempted_count, accuracy_pct),
            )
        )

    # Topic-level diagnostics
    topic_groups: dict[tuple[Subject, str], list[QuestionAttempt]] = defaultdict(list)
    for a in all_attempts:
        topic_groups[(a.question.subject, a.question.topic)].append(a)

    topic_diagnostics: list[TopicDiagnosticItem] = []
    for (subj, topic), attempts in topic_groups.items():
        attempted = len(attempts)
        correct = sum(1 for a in attempts if a.is_correct)
        accuracy_pct = round((correct / attempted) * 100, 1) if attempted > 0 else 0.0
        unassisted_correct = sum(
            1 for a in attempts if a.is_correct and a.hints_used == 0
        )
        avg_time = (
            round(sum(a.time_spent_seconds for a in attempts) / attempted, 1)
            if attempted > 0
            else 0.0
        )
        topic_diagnostics.append(
            TopicDiagnosticItem(
                subject=subj,
                topic=topic,
                attempted=attempted,
                correct=correct,
                accuracy_pct=accuracy_pct,
                unassisted_correct=unassisted_correct,
                avg_time_seconds=avg_time,
                mastery_tier=_topic_mastery_tier(accuracy_pct),
            )
        )

    topic_diagnostics.sort(
        key=lambda t: (t.accuracy_pct, -t.attempted, t.subject.value, t.topic)
    )

    # Hint distribution (0..3)
    hint_buckets: dict[int, list[QuestionAttempt]] = {0: [], 1: [], 2: [], 3: []}
    for a in all_attempts:
        bucket = min(max(a.hints_used, 0), 3)
        hint_buckets[bucket].append(a)

    hint_distribution: list[HintDistributionItem] = []
    for level in range(4):
        bucket_attempts = hint_buckets[level]
        count = len(bucket_attempts)
        correct_count = sum(1 for a in bucket_attempts if a.is_correct)
        acc = round((correct_count / count) * 100, 1) if count > 0 else 0.0
        hint_distribution.append(
            HintDistributionItem(
                hints_used=level,
                label=_HINT_LABELS[level],
                count=count,
                correct_count=correct_count,
                accuracy_pct=acc,
            )
        )

    recommendations = _build_recommendations(
        total_answered=total_answered,
        overall_accuracy_pct=overall_accuracy_pct,
        unassisted_solve_rate_pct=unassisted_solve_rate_pct,
        avg_time_per_question_seconds=avg_time_per_question_seconds,
        subject_breakdown=subject_breakdown,
        topic_diagnostics=topic_diagnostics,
        hint_distribution=hint_distribution,
    )

    return StudentInsightsResponse(
        user_id=user.id,
        full_name=user.full_name,
        grade_level=user.grade_level,
        total_questions_answered=total_answered,
        overall_accuracy_pct=overall_accuracy_pct,
        unassisted_solve_rate_pct=unassisted_solve_rate_pct,
        avg_time_per_question_seconds=avg_time_per_question_seconds,
        mock_exam_best_score=mock_exam_best_score,
        subject_breakdown=subject_breakdown,
        topic_diagnostics=topic_diagnostics,
        hint_distribution=hint_distribution,
        recommendations=recommendations,
    )


def _build_recommendations(
    *,
    total_answered: int,
    overall_accuracy_pct: float,
    unassisted_solve_rate_pct: float,
    avg_time_per_question_seconds: float,
    subject_breakdown: list[SubjectBreakdownItem],
    topic_diagnostics: list[TopicDiagnosticItem],
    hint_distribution: list[HintDistributionItem],
) -> list[str]:
    if total_answered == 0:
        return [
            "Start a practice session in AMC Math, ELA, Science, or Social Studies to unlock personalized topic diagnostics.",
            "Use the AI Tutor's progressive clues (Clue 1 to Clue 3) to build independent problem-solving habits.",
        ]

    recs: list[str] = []

    weak_topics = [t for t in topic_diagnostics if t.accuracy_pct < 65.0]
    if weak_topics:
        top_weak = weak_topics[0]
        recs.append(
            f"Priority focus on {top_weak.topic} ({_SUBJECT_LABELS[top_weak.subject]}): "
            f"{top_weak.accuracy_pct}% accuracy across {top_weak.attempted} "
            f"question{'s' if top_weak.attempted != 1 else ''}."
        )

    high_clue_subjects = [
        s for s in subject_breakdown if s.attempted_count > 0 and s.avg_hints_used >= 1.5
    ]
    if high_clue_subjects:
        top_clue = max(high_clue_subjects, key=lambda s: s.avg_hints_used)
        recs.append(
            f"High AI clue reliance in {_SUBJECT_LABELS[top_clue.subject]} "
            f"(avg {top_clue.avg_hints_used} clues/question); encourage attempting problems "
            f"independently before requesting Clue 3."
        )
    elif hint_distribution[3].count > 0:
        recs.append(
            f"Clue 3 (Worked Example) was used on {hint_distribution[3].count} "
            f"question{'s' if hint_distribution[3].count != 1 else ''}; review those topics "
            f"with 0-clue practice to confirm retention."
        )

    math_summary = next(
        (s for s in subject_breakdown if s.subject == Subject.AMC_MATH), None
    )
    if math_summary and math_summary.attempted_count > 0 and math_summary.accuracy_pct >= 80.0:
        recs.append(
            f"Strong AMC Math accuracy ({math_summary.accuracy_pct}%) — ready for a timed "
            f"25-question AMC 8 Mock Exam."
        )

    if len(recs) < 2:
        recs.append(
            f"Independent solve rate is {unassisted_solve_rate_pct}% "
            f"(overall accuracy {overall_accuracy_pct}% across {total_answered} questions)."
        )
    if len(recs) < 2:
        recs.append(
            f"Average pace is {avg_time_per_question_seconds}s per question — steady pacing "
            f"for middle school assessments."
        )

    return recs[:4]
