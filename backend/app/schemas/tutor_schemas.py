"""Pydantic v2 request and response schemas for the Socratic AI tutor."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.db.models import TutorRole


class TutorChatRequest(BaseModel):
    """Payload for sending a student message to the AI tutor."""

    session_id: uuid.UUID
    question_id: uuid.UUID
    student_message: str = Field(..., min_length=1, max_length=4000)
    current_draft_answer: str | None = Field(default=None, max_length=255)


class TutorChatResponse(BaseModel):
    """AI tutor reply with progressive hint tier metadata."""

    reply_markdown: str
    hint_level: int = Field(..., ge=1, le=3)
    hints_remaining: int = Field(..., ge=0, le=2)
    step_verified: bool | None = None


class TutorHistoryMessage(BaseModel):
    """Serialized historical tutor message for restoring conversation state."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: TutorRole
    content: str
    hint_level: int
    created_at: datetime
