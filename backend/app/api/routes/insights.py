"""API routes for Parent & Teacher Insights and CSV progress export."""

from __future__ import annotations

import csv
import io
import re
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.insights_schemas import StudentInsightsResponse
from app.services.insights_service import (
    _load_user_and_sessions,
    build_student_insights,
)

router = APIRouter(tags=["insights"])

_CSV_HEADERS = [
    "Date",
    "Session ID",
    "Mode",
    "Subject",
    "Grade Level",
    "Topic",
    "Difficulty (1-5)",
    "Student Answer",
    "Correct Answer",
    "Result (Correct/Incorrect/Blank)",
    "Hints Used (0-3)",
    "Time Spent (sec)",
]


def _slugify_name(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")
    return slug or "student"


@router.get("/api/users/{user_id}/insights", response_model=StudentInsightsResponse)
async def get_student_insights(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> StudentInsightsResponse:
    """Return Parent & Teacher Insights analytics for a student."""
    return await build_student_insights(db, user_id)


@router.get("/api/users/{user_id}/insights/export.csv")
async def export_student_insights_csv(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Export all question attempts for a student as a spreadsheet-ready CSV."""
    user, sessions = await _load_user_and_sessions(db, user_id)

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(_CSV_HEADERS)

    for session in sessions:
        for attempt in sorted(session.attempts, key=lambda a: a.created_at):
            question = attempt.question
            raw_answer = (attempt.student_answer or "").strip()
            if raw_answer == "":
                result_label = "Blank"
            elif attempt.is_correct:
                result_label = "Correct"
            else:
                result_label = "Incorrect"

            writer.writerow(
                [
                    attempt.created_at.strftime("%Y-%m-%d %H:%M"),
                    str(session.id),
                    session.mode.value,
                    question.subject.value,
                    question.grade_level,
                    question.topic,
                    question.difficulty,
                    raw_answer,
                    question.correct_answer,
                    result_label,
                    attempt.hints_used,
                    attempt.time_spent_seconds,
                ]
            )

    buffer.seek(0)
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    student_slug = _slugify_name(user.full_name)
    filename = f"cluecraft_progress_{student_slug}_{today_str}.csv"

    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/api/users/{user_id}/review-queue")
async def get_review_queue(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    """Return unmastered missed question counts and top 3 weakest topics."""
    from sqlalchemy import select
    from app.db.models import Question, Subject
    from app.schemas.insights_schemas import ReviewQueueResponse, WeakestTopicItem
    from app.services.question_puller import get_unmastered_missed_question_ids

    insights = await build_student_insights(db, user_id)
    missed_ids = await get_unmastered_missed_question_ids(db, user_id)

    missed_by_subject: dict[Subject, int] = {subj: 0 for subj in Subject}
    if missed_ids:
        subj_rows = (
            await db.scalars(
                select(Question.subject).where(Question.id.in_(missed_ids))
            )
        ).all()
        for subj in subj_rows:
            missed_by_subject[subj] += 1

    weakest_topics = [
        WeakestTopicItem(
            subject=t.subject,
            topic=t.topic,
            accuracy_pct=t.accuracy_pct,
            attempted=t.attempted,
        )
        for t in insights.topic_diagnostics[:3]
    ]

    return ReviewQueueResponse(
        missed_questions_count=len(missed_ids),
        missed_by_subject=missed_by_subject,
        weakest_topics=weakest_topics,
    )


@router.get("/api/users/{user_id}/gamification")
async def get_student_gamification(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    """Return XP, level, study streak, and earned/locked achievement badges."""
    from app.services.gamification_service import get_user_gamification

    return await get_user_gamification(db, user_id)
