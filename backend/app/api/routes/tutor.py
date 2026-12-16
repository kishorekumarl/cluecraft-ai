"""FastAPI routes for the Grade-Aware Socratic AI Tutor."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.agent.tutor_graph import build_tutor_graph
from app.core.rate_limit import limiter
from app.db.models import (
    Question,
    QuestionAttempt,
    SessionMode,
    SessionStatus,
    TestSession,
    TutorMessage,
    TutorRole,
    User,
)
from app.db.session import get_db
from app.schemas.tutor_schemas import (
    TutorChatRequest,
    TutorChatResponse,
    TutorHistoryMessage,
)

router = APIRouter(prefix="/api/tutor", tags=["tutor"])


def get_tutor_llm_override() -> BaseChatModel | None:
    """Dependency hook allowing tests to inject a mock LLM."""
    return None


def _extract_step_verified(messages: list, start_idx: int) -> bool | None:
    """Inspect newly generated ToolMessages for verify_student_math_step results."""
    for msg in messages[start_idx:]:
        if isinstance(msg, ToolMessage):
            content = str(msg.content).strip()
            if content == "VALID_STEP":
                return True
            if content == "INVALID_STEP":
                return False
    return None


@router.post("/chat", response_model=TutorChatResponse)
@limiter.limit("20/minute")
async def tutor_chat(
    request: Request,
    payload: TutorChatRequest,
    db: AsyncSession = Depends(get_db),
    llm_override: BaseChatModel | None = Depends(get_tutor_llm_override),
) -> TutorChatResponse:
    """Send a student message to the Socratic AI tutor for a PRACTICE session."""
    session = await db.scalar(
        select(TestSession).where(TestSession.id == payload.session_id)
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"TestSession {payload.session_id} not found.",
        )

    if session.mode == SessionMode.ASSESSMENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="AI tutor hints are disabled during ASSESSMENT mode.",
        )

    if (
        session.mode == SessionMode.AMC8_MOCK
        and session.status == SessionStatus.IN_PROGRESS
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="AI tutor hints are disabled during an active AMC 8 Mock Exam.",
        )

    user = await db.scalar(select(User).where(User.id == session.user_id))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User {session.user_id} not found.",
        )

    question = await db.scalar(
        select(Question)
        .options(joinedload(Question.passage))
        .where(Question.id == payload.question_id)
    )
    if question is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Question {payload.question_id} not found.",
        )

    history_rows = (
        await db.scalars(
            select(TutorMessage)
            .where(
                TutorMessage.session_id == session.id,
                TutorMessage.question_id == question.id,
            )
            .order_by(TutorMessage.created_at.asc())
        )
    ).all()

    prior_assistant_count = sum(
        1 for row in history_rows if row.role == TutorRole.ASSISTANT
    )

    lc_messages = []
    for row in history_rows:
        if row.role == TutorRole.USER:
            lc_messages.append(HumanMessage(content=row.content))
        else:
            lc_messages.append(AIMessage(content=row.content))
    lc_messages.append(HumanMessage(content=payload.student_message))
    initial_msg_count = len(lc_messages)

    graph = build_tutor_graph(llm=llm_override)
    result = await graph.ainvoke(
        {
            "messages": lc_messages,
            "grade_level": user.grade_level,
            "subject": question.subject.value,
            "topic": question.topic,
            "question_prompt": question.prompt_latex,
            "passage_content": question.passage.content if question.passage else None,
            "solution_steps": question.solution_steps,
            "correct_answer": question.correct_answer,
            "prior_assistant_count": prior_assistant_count,
            "hint_level": 1,
            "student_draft": payload.current_draft_answer,
            "system_prompt": "",
        }
    )

    final_messages = result["messages"]
    reply_markdown = str(final_messages[-1].content)
    hint_level = int(result["hint_level"])
    step_verified = _extract_step_verified(final_messages, initial_msg_count)

    db.add(
        TutorMessage(
            session_id=session.id,
            question_id=question.id,
            role=TutorRole.USER,
            content=payload.student_message,
            hint_level=0,
        )
    )
    db.add(
        TutorMessage(
            session_id=session.id,
            question_id=question.id,
            role=TutorRole.ASSISTANT,
            content=reply_markdown,
            hint_level=hint_level,
        )
    )

    existing_attempt = await db.scalar(
        select(QuestionAttempt).where(
            QuestionAttempt.session_id == session.id,
            QuestionAttempt.question_id == question.id,
        )
    )
    if existing_attempt is not None:
        existing_attempt.hints_used += 1

    await db.commit()

    return TutorChatResponse(
        reply_markdown=reply_markdown,
        hint_level=hint_level,
        hints_remaining=max(0, 3 - hint_level),
        step_verified=step_verified,
    )


@router.get(
    "/history/{session_id}/{question_id}",
    response_model=list[TutorHistoryMessage],
)
async def get_tutor_history(
    session_id: uuid.UUID,
    question_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> list[TutorHistoryMessage]:
    """Return saved tutor chat messages for restoring conversation state."""
    rows = (
        await db.scalars(
            select(TutorMessage)
            .where(
                TutorMessage.session_id == session_id,
                TutorMessage.question_id == question_id,
            )
            .order_by(TutorMessage.created_at.asc())
        )
    ).all()
    return [TutorHistoryMessage.model_validate(row) for row in rows]
