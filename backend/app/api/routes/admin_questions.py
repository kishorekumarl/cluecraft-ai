"""Admin FastAPI routes for bulk question import and AI question generation."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from langchain_core.language_models.chat_models import BaseChatModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.import_schemas import (
    GeneratePackRequest,
    ImportReportResponse,
    QuestionPackPayload,
)
from app.services.question_generator import generate_question_pack
from app.services.question_importer import import_question_pack

router = APIRouter(prefix="/api/admin/questions", tags=["admin-questions"])


def get_generator_llm_override() -> BaseChatModel | None:
    """Dependency hook allowing tests to inject a mock LLM."""
    return None


@router.post("/import", response_model=ImportReportResponse)
async def import_questions_endpoint(
    payload: QuestionPackPayload,
    dry_run: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> ImportReportResponse:
    """Validate and idempotently import a QuestionPackPayload into PostgreSQL."""
    return await import_question_pack(db, payload, dry_run=dry_run)


@router.post("/generate", response_model=QuestionPackPayload)
async def generate_questions_endpoint(
    payload: GeneratePackRequest,
    llm_override: BaseChatModel | None = Depends(get_generator_llm_override),
) -> QuestionPackPayload:
    """Generate a SymPy-verified QuestionPackPayload preview."""
    return await generate_question_pack(
        subject=payload.subject,
        grade_level=payload.grade_level,
        topic=payload.topic,
        count=payload.count,
        difficulty_range=(payload.difficulty_min, payload.difficulty_max),
        include_passage=payload.include_passage,
        llm=llm_override,
    )
