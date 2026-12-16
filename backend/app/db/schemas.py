"""Pydantic v2 schemas for validating question bank entities and seed payloads."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.db.models import (
    QuestionType,
    SessionMode,
    SessionStatus,
    Subject,
    TutorRole,
)


class ChoiceSchema(BaseModel):
    """Single multiple-choice option."""

    label: str = Field(..., min_length=1, max_length=10)
    text: str = Field(..., min_length=1)


class UserCreate(BaseModel):
    """Validated user creation payload."""

    email: str = Field(..., min_length=3, max_length=255)
    full_name: str = Field(..., min_length=1, max_length=255)
    grade_level: Literal[6, 7, 8]


class UserRead(UserCreate):
    """Serialized user record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime


class PassageCreate(BaseModel):
    """Validated reading passage creation payload."""

    title: str = Field(..., min_length=1, max_length=255)
    content: str = Field(..., min_length=20)
    grade_level: Literal[6, 7, 8]
    lexile_band: str | None = Field(default=None, max_length=64)


class PassageRead(PassageCreate):
    """Serialized reading passage record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime


class QuestionCreate(BaseModel):
    """Validated question creation payload."""

    subject: Subject
    grade_level: Literal[6, 7, 8]
    topic: str = Field(..., min_length=1, max_length=120)
    difficulty: int = Field(..., ge=1, le=5)
    question_type: QuestionType
    passage_id: uuid.UUID | None = None
    prompt_latex: str = Field(..., min_length=1)
    choices: list[ChoiceSchema] | None = None
    correct_answer: str = Field(..., min_length=1, max_length=255)
    solution_steps: list[str] = Field(..., min_length=1)

    @model_validator(mode="after")
    def validate_choices_and_answer(self) -> "QuestionCreate":
        if self.question_type == QuestionType.MULTIPLE_CHOICE:
            if not self.choices or len(self.choices) < 2:
                raise ValueError(
                    "MULTIPLE_CHOICE questions must include at least 2 choices."
                )
            labels = {choice.label for choice in self.choices}
            if self.correct_answer not in labels:
                raise ValueError(
                    f"correct_answer '{self.correct_answer}' must match a choice label in {sorted(labels)}."
                )
        elif self.choices is not None:
            raise ValueError("NUMERIC_INPUT questions must not define choices.")
        return self


class QuestionRead(QuestionCreate):
    """Serialized question record with optional passage."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    passage: PassageRead | None = None


class TestSessionRead(BaseModel):
    """Serialized test session record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    subject: Subject
    mode: SessionMode
    current_difficulty: int
    status: SessionStatus
    started_at: datetime
    completed_at: datetime | None = None


class QuestionAttemptRead(BaseModel):
    """Serialized question attempt record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    question_id: uuid.UUID
    student_answer: str
    is_correct: bool
    hints_used: int
    time_spent_seconds: int
    created_at: datetime


class TutorMessageRead(BaseModel):
    """Serialized tutor message record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    question_id: uuid.UUID
    role: TutorRole
    content: str
    hint_level: int
    created_at: datetime
