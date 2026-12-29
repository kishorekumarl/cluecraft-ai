"""Pydantic v2 schemas for Parent & Teacher Insights and CSV export."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel

from app.db.models import Subject

SubjectStatusLabel = Literal["Strong", "Developing", "Needs Focus", "Not Started"]
TopicMasteryTier = Literal["Mastered", "Practicing", "Priority Focus"]


class SubjectBreakdownItem(BaseModel):
    """Per-subject mastery summary."""

    subject: Subject
    attempted_count: int
    correct_count: int
    accuracy_pct: float
    peak_difficulty: int
    avg_hints_used: float
    status_label: SubjectStatusLabel


class TopicDiagnosticItem(BaseModel):
    """Topic-level accuracy, independence, and pacing diagnostics."""

    subject: Subject
    topic: str
    attempted: int
    correct: int
    accuracy_pct: float
    unassisted_correct: int
    avg_time_seconds: float
    mastery_tier: TopicMasteryTier


class HintDistributionItem(BaseModel):
    """Accuracy and volume bucketed by AI clue level (0-3)."""

    hints_used: int
    label: str
    count: int
    correct_count: int
    accuracy_pct: float


class StudentInsightsResponse(BaseModel):
    """Complete Parent & Teacher Insights payload for a student."""

    user_id: uuid.UUID
    full_name: str
    grade_level: int
    total_questions_answered: int
    overall_accuracy_pct: float
    unassisted_solve_rate_pct: float
    avg_time_per_question_seconds: float
    mock_exam_best_score: int | None
    subject_breakdown: list[SubjectBreakdownItem]
    topic_diagnostics: list[TopicDiagnosticItem]
    hint_distribution: list[HintDistributionItem]
    recommendations: list[str]


class WeakestTopicItem(BaseModel):
    """Top weak topic summary for the home page quick-drill chips."""

    subject: Subject
    topic: str
    accuracy_pct: float
    attempted: int


class ReviewQueueResponse(BaseModel):
    """Pending missed questions and weakest topics for a student."""

    missed_questions_count: int
    missed_by_subject: dict[Subject, int]
    weakest_topics: list[WeakestTopicItem]
