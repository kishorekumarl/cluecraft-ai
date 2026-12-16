"""FastAPI routes for Timed AMC 8 Mock Exam Mode."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.mock_exam_schemas import (
    MockExamAnswerPatchRequest,
    MockExamResultResponse,
    MockExamSavedAnswer,
    MockExamStartRequest,
    MockExamStateResponse,
)
from app.services.mock_exam_service import (
    get_mock_exam_state,
    save_mock_exam_answer,
    start_mock_exam,
    submit_mock_exam,
)

router = APIRouter(prefix="/api/mock-exam", tags=["mock-exam"])


@router.post(
    "/start",
    response_model=MockExamStateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def start_mock_exam_endpoint(
    payload: MockExamStartRequest,
    db: AsyncSession = Depends(get_db),
) -> MockExamStateResponse:
    """Start a 25-question, 40-minute AMC 8 Mock Exam."""
    return await start_mock_exam(db, payload.user_id)


@router.get("/{session_id}", response_model=MockExamStateResponse)
async def get_mock_exam_endpoint(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> MockExamStateResponse:
    """Fetch mock exam state and saved answers for reload recovery."""
    return await get_mock_exam_state(db, session_id)


@router.patch("/{session_id}/answer", response_model=MockExamSavedAnswer)
async def patch_mock_exam_answer_endpoint(
    session_id: uuid.UUID,
    payload: MockExamAnswerPatchRequest,
    db: AsyncSession = Depends(get_db),
) -> MockExamSavedAnswer:
    """Auto-save an answer or flag toggle during an active mock exam."""
    return await save_mock_exam_answer(db, session_id, payload)


@router.post("/{session_id}/submit", response_model=MockExamResultResponse)
async def submit_mock_exam_endpoint(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> MockExamResultResponse:
    """Submit and score an AMC 8 Mock Exam."""
    return await submit_mock_exam(db, session_id)
