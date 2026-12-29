"""Pydantic v2 schemas for Timed AMC 8 Mock Exam Mode."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.db.models import QuestionType, Subject
from app.schemas.gamification_schemas import GamificationUpdate


class MockExamStartRequest(BaseModel):
    """Payload to start a 25-question, 40-minute AMC 8 Mock Exam."""

    user_id: uuid.UUID


class MockExamSavedAnswer(BaseModel):
    """Persisted answer and flag state for a single question in a mock exam."""

    student_answer: str = ""
    is_flagged: bool = False


class MockExamQuestionItem(BaseModel):
    """Sanitized AMC 8 question item (never exposes correct_answer or solution_steps)."""

    question_number: int = Field(..., ge=1)
    question_id: uuid.UUID
    subject: Subject
    grade_level: int = Field(..., ge=6, le=8)
    topic: str
    difficulty: int = Field(..., ge=1, le=5)
    question_type: QuestionType
    prompt_latex: str
    choices: list[dict[str, Any]] | None = None


class MockExamStateResponse(BaseModel):
    """Full mock exam state returned on start or resume."""

    session_id: uuid.UUID
    expires_at: datetime
    server_now: datetime
    questions: list[MockExamQuestionItem]
    saved_answers: dict[str, MockExamSavedAnswer]


class MockExamAnswerPatchRequest(BaseModel):
    """Auto-save payload for updating an answer or flag during an active mock exam."""

    question_id: uuid.UUID
    student_answer: str | None = Field(default=None, max_length=255)
    is_flagged: bool | None = None


class MockExamTopicBreakdown(BaseModel):
    """Topic-level accuracy breakdown for a completed mock exam."""

    topic: str
    total: int = Field(..., ge=0)
    correct: int = Field(..., ge=0)
    accuracy: float = Field(..., ge=0.0, le=1.0)


class MockExamReviewItem(BaseModel):
    """Per-question post-exam review with solution steps."""

    question_number: int
    question_id: uuid.UUID
    topic: str
    difficulty: int
    question_type: QuestionType
    prompt_latex: str
    choices: list[dict[str, Any]] | None = None
    student_answer: str
    correct_answer: str
    is_correct: bool
    is_flagged: bool
    solution_steps: list[str]


class MockExamResultResponse(BaseModel):
    """Official AMC 8 Mock Exam score report and question-by-question review."""

    session_id: uuid.UUID
    total_score: int = Field(..., ge=0)
    max_score: int = Field(..., ge=1)
    gamification: GamificationUpdate | None = None
    answered_count: int = Field(..., ge=0)
    blank_count: int = Field(..., ge=0)
    time_taken_seconds: int = Field(..., ge=0)
    topic_breakdown: list[MockExamTopicBreakdown]
    review_items: list[MockExamReviewItem]
