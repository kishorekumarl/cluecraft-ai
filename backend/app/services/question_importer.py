"""Idempotent bulk importer for ClueCraft AI question packs."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Passage, Question
from app.schemas.import_schemas import ImportReportResponse, QuestionPackPayload


async def import_question_pack(
    db: AsyncSession,
    payload: QuestionPackPayload,
    dry_run: bool = False,
) -> ImportReportResponse:
    """Validate and idempotently upsert a QuestionPackPayload into PostgreSQL."""
    passages_inserted = 0
    passages_skipped = 0
    questions_inserted = 0
    questions_skipped = 0
    errors: list[str] = []

    passage_ref_to_id: dict[str, uuid.UUID] = {}

    for idx, p_item in enumerate(payload.passages):
        existing_passage = await db.scalar(
            select(Passage).where(
                Passage.title == p_item.title,
                Passage.grade_level == p_item.grade_level,
            )
        )
        if existing_passage is None:
            # Also check by unique title to avoid IntegrityError
            existing_passage = await db.scalar(
                select(Passage).where(Passage.title == p_item.title)
            )

        if existing_passage is not None:
            passages_skipped += 1
            passage_ref_to_id[p_item.external_ref] = existing_passage.id
        else:
            passages_inserted += 1
            if not dry_run:
                new_passage = Passage(
                    title=p_item.title,
                    content=p_item.content,
                    grade_level=p_item.grade_level,
                    lexile_band=p_item.lexile_band,
                )
                db.add(new_passage)
                await db.flush()
                passage_ref_to_id[p_item.external_ref] = new_passage.id
            else:
                # Placeholder UUID for dry-run reference resolution
                passage_ref_to_id[p_item.external_ref] = uuid.uuid4()

    for idx, q_item in enumerate(payload.questions):
        resolved_passage_id: uuid.UUID | None = None
        if q_item.passage_ref:
            if q_item.passage_ref in passage_ref_to_id:
                resolved_passage_id = passage_ref_to_id[q_item.passage_ref]
            else:
                db_passage = await db.scalar(
                    select(Passage).where(Passage.title == q_item.passage_ref)
                )
                if db_passage is not None:
                    resolved_passage_id = db_passage.id
                else:
                    errors.append(
                        f"Question[{idx}] ({q_item.external_ref}): "
                        f"passage_ref '{q_item.passage_ref}' not found in pack or database."
                    )
                    continue

        existing_q = await db.scalar(
            select(Question).where(
                Question.subject == q_item.subject,
                Question.grade_level == q_item.grade_level,
                Question.prompt_latex == q_item.prompt_latex,
            )
        )
        if existing_q is not None:
            questions_skipped += 1
            continue

        questions_inserted += 1
        if not dry_run:
            db.add(
                Question(
                    subject=q_item.subject,
                    grade_level=q_item.grade_level,
                    topic=q_item.topic,
                    difficulty=q_item.difficulty,
                    question_type=q_item.question_type,
                    passage_id=resolved_passage_id,
                    prompt_latex=q_item.prompt_latex,
                    choices=(
                        [c.model_dump() for c in q_item.choices]
                        if q_item.choices is not None
                        else None
                    ),
                    correct_answer=q_item.correct_answer,
                    solution_steps=q_item.solution_steps,
                )
            )

    if not dry_run:
        await db.commit()

    return ImportReportResponse(
        pack_name=payload.pack_name,
        passages_inserted=passages_inserted,
        passages_skipped=passages_skipped,
        questions_inserted=questions_inserted,
        questions_skipped=questions_skipped,
        errors=errors,
    )
