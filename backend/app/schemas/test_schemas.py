"""Pydantic v2 request and response schemas for the test engine API."""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.db.models import QuestionType, SessionMode, SessionStatus, Subject
from app.schemas.gamification_schemas import GamificationUpdate


class PassageSummary(BaseModel):
    """Reading passage payload embedded in ELA question responses."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    content: str


class SessionProgress(BaseModel):
    """Live progress snapshot for an active test session."""

    answered_count: int = Field(..., ge=0)
    correct_count: int = Field(..., ge=0)
    current_difficulty: int = Field(..., ge=1, le=5)


class StartSessionRequest(BaseModel):
    """Payload to start a new adaptive test session."""

    user_id: uuid.UUID
    subject: Subject = Subject.AMC_MATH
    mode: SessionMode
    topic_filter: str | None = Field(default=None, max_length=120)


class QuestionResponse(BaseModel):
    """Student-facing question payload (never exposes correct_answer or solution_steps)."""

    session_id: uuid.UUID
    question_id: uuid.UUID
    subject: Subject
    grade_level: int = Field(..., ge=6, le=8)
    topic: str
    difficulty: int = Field(..., ge=1, le=5)
    question_type: QuestionType
    prompt_latex: str
    choices: list[dict[str, Any]] | None = None
    passage: PassageSummary | None = None
    session_progress: SessionProgress
    mode: SessionMode | None = None
    topic_filter: str | None = None


class SubmitAnswerRequest(BaseModel):
    """Payload for submitting a student's answer to a question."""

    session_id: uuid.UUID
    question_id: uuid.UUID
    student_answer: str = Field(..., min_length=1, max_length=255)
    time_spent_seconds: int = Field(default=0, ge=0)
    hints_used: int = Field(default=0, ge=0)


class SubmitAnswerResponse(BaseModel):
    """Grading result, first explanation step, updated difficulty, and next question."""

    is_correct: bool
    correct_answer: str
    explanation: str
    updated_difficulty: int = Field(..., ge=1, le=5)
    next_question: QuestionResponse | None = None
    gamification: GamificationUpdate | None = None


class TopicAccuracy(BaseModel):
    """Accuracy breakdown for a single topic."""

    topic: str
    answered: int = Field(..., ge=0)
    correct: int = Field(..., ge=0)
    accuracy: float = Field(..., ge=0.0, le=1.0)


class SessionSummaryResponse(BaseModel):
    """Analytics summary for a test session."""

    session_id: uuid.UUID
    subject: Subject
    mode: SessionMode
    status: SessionStatus
    total_answered: int = Field(..., ge=0)
    total_correct: int = Field(..., ge=0)
    overall_accuracy: float = Field(..., ge=0.0, le=1.0)
    accuracy_by_topic: list[TopicAccuracy]
    average_difficulty: float = Field(..., ge=0.0, le=5.0)
    total_hints_used: int = Field(..., ge=0)
    xp_earned: int = Field(default=0, ge=0)
