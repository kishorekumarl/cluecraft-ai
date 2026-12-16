"""Pydantic v2 schemas for student authentication and progress dashboard."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.db.models import SessionMode, SessionStatus, Subject


class UserProfile(BaseModel):
    """Public student profile returned by auth and dashboard endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    grade_level: Literal[6, 7, 8]
    avatar_icon: str
    created_at: datetime


class RegisterRequest(BaseModel):
    """Student registration payload."""

    email: str = Field(..., min_length=3, max_length=255)
    full_name: str = Field(..., min_length=1, max_length=255)
    grade_level: Literal[6, 7, 8]
    password: str = Field(..., min_length=6, max_length=128)
    avatar_icon: str = Field(default="compass", min_length=1, max_length=64)


class LoginRequest(BaseModel):
    """Student login payload."""

    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)


class AuthResponse(BaseModel):
    """JWT token and authenticated student profile."""

    access_token: str
    token_type: str = "bearer"
    user: UserProfile


class RecentSessionItem(BaseModel):
    """Summary of a recent test session for the student dashboard."""

    session_id: uuid.UUID
    subject: Subject
    mode: SessionMode
    status: SessionStatus
    current_difficulty: int
    answered_count: int
    correct_count: int
    started_at: datetime
    completed_at: datetime | None = None


class UserDashboardResponse(BaseModel):
    """Aggregated multi-subject progress dashboard for a student."""

    user: UserProfile
    total_sessions_completed: int
    overall_accuracy: float = Field(..., ge=0.0, le=1.0)
    highest_difficulty_by_subject: dict[Subject, int]
    recent_sessions: list[RecentSessionItem]
