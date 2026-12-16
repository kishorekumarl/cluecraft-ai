"""SymPy-verified AI question pack generator using LangChain structured output."""

from __future__ import annotations

import logging
import re
from typing import Any, Literal

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field
from sympy import simplify
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

from app.agent.tutor_graph import get_tutor_llm
from app.db.models import QuestionType, Subject
from app.schemas.import_schemas import (
    ImportChoiceItem,
    ImportPassageItem,
    ImportQuestionItem,
    QuestionPackPayload,
)

logger = logging.getLogger(__name__)

_SYMPY_TRANSFORMATIONS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)


class _GeneratedQuestionItem(BaseModel):
    """Structured LLM output for a single generated question."""

    external_ref: str | None = None
    topic: str
    difficulty: int = Field(..., ge=1, le=5)
    question_type: QuestionType
    passage_ref: str | None = None
    prompt_latex: str
    choices: list[ImportChoiceItem] | None = None
    correct_answer: str
    solution_steps: list[str] = Field(..., min_length=2)
    sympy_verification_expr: str | None = Field(
        default=None,
        description="For AMC_MATH, a SymPy-parseable expression evaluating to the exact answer (e.g. '3*4 + 5').",
    )


class _GeneratedQuestionPack(BaseModel):
    """Structured LLM output for a complete question pack."""

    pack_name: str
    passages: list[ImportPassageItem] = Field(default_factory=list)
    questions: list[_GeneratedQuestionItem] = Field(..., min_length=1)


def _clean_math_text(raw: str) -> str:
    """Normalize LaTeX delimiters, fractions, commas, and trailing units for SymPy."""
    cleaned = raw.strip()
    if cleaned.startswith("$$") and cleaned.endswith("$$") and len(cleaned) >= 4:
        cleaned = cleaned[2:-2].strip()
    elif cleaned.startswith("$") and cleaned.endswith("$") and len(cleaned) >= 2:
        cleaned = cleaned[1:-1].strip()

    cleaned = re.sub(r"(?<=\d),(?=\d{3}\b)", "", cleaned)
    cleaned = re.sub(r"\\(?:d|t)?frac\{([^{}]+)\}\{([^{}]+)\}", r"(\1)/(\2)", cleaned)
    cleaned = re.sub(r"\\sqrt\{([^{}]+)\}", r"sqrt(\1)", cleaned)
    cleaned = cleaned.replace("\\times", "*").replace("\\cdot", "*")
    cleaned = re.sub(r"\s+[a-zA-Z%°]+(?:\s+[a-zA-Z%°]+)*$", "", cleaned).strip()
    return cleaned


def _verify_math_item_with_reason(
    item: _GeneratedQuestionItem,
) -> tuple[bool, str | None]:
    """Deterministically verify an AMC_MATH item against sympy_verification_expr."""
    if not item.sympy_verification_expr:
        return False, "missing sympy_verification_expr"

    try:
        expected_expr = parse_expr(
            _clean_math_text(item.sympy_verification_expr),
            transformations=_SYMPY_TRANSFORMATIONS,
        )
    except Exception as exc:
        return False, f"unparseable sympy_verification_expr ({exc})"

    target_raw: str | None = None
    if item.question_type == QuestionType.NUMERIC_INPUT:
        target_raw = item.correct_answer
    elif item.choices:
        for choice in item.choices:
            if choice.label == item.correct_answer:
                target_raw = choice.text
                break

    if not target_raw:
        return False, f"correct_answer '{item.correct_answer}' not found in choices"

    cleaned_target = _clean_math_text(target_raw)
    try:
        actual_expr = parse_expr(
            cleaned_target, transformations=_SYMPY_TRANSFORMATIONS
        )
        diff = simplify(expected_expr - actual_expr)
        if diff == 0 or diff.equals(0) is True:
            return True, None
        if diff.is_number and abs(complex(diff.evalf())) < 1e-9:
            return True, None
        return (
            False,
            f"SymPy mismatch: expr={expected_expr} vs answer={actual_expr}",
        )
    except Exception as exc:
        return False, f"unparseable answer '{cleaned_target}' ({exc})"


def verify_generated_math_item(item: _GeneratedQuestionItem) -> bool:
    """Deterministically verify an AMC_MATH item's answer against sympy_verification_expr."""
    ok, _ = _verify_math_item_with_reason(item)
    return ok


def _build_generation_prompt(
    *,
    subject: Subject,
    grade_level: Literal[6, 7, 8],
    topic: str,
    count: int,
    difficulty_min: int,
    difficulty_max: int,
    include_passage: bool,
) -> str:
    if subject == Subject.AMC_MATH:
        return (
            f"Generate {count} original AMC 8-style competition math questions for Grade {grade_level} "
            f"on the topic '{topic}' spanning difficulties {difficulty_min} to {difficulty_max}.\n"
            "Requirements:\n"
            "- Format math notation with clean `$...$` LaTeX.\n"
            "- Include 3 progressive `solution_steps` per question.\n"
            "- Provide `sympy_verification_expr` (e.g., '3*4 + 5') that evaluates to the exact answer.\n"
            "- For MULTIPLE_CHOICE math questions, keep choice `text` purely numeric or symbolic "
            "(e.g., `24` or `3/4`) without unit words inside the choice text; put units in `prompt_latex` instead."
        )

    passage_note = (
        "First generate 1 engaging Grade-appropriate reading passage, lab experiment scenario with data, "
        "or historical primary source excerpt in `passages` with `external_ref`, then link all questions "
        "to it via `passage_ref`.\n"
        if include_passage
        else ""
    )
    return (
        f"Generate {count} original {subject.value} questions for Grade {grade_level} "
        f"on the topic '{topic}' spanning difficulties {difficulty_min} to {difficulty_max}.\n"
        f"{passage_note}"
        "- Provide 4 MULTIPLE_CHOICE options (A-D) and 3 progressive `solution_steps` per question."
    )


async def generate_question_pack(
    *,
    subject: Subject,
    grade_level: Literal[6, 7, 8],
    topic: str,
    count: int = 5,
    difficulty_range: tuple[int, int] = (1, 5),
    include_passage: bool = False,
    llm: BaseChatModel | None = None,
) -> QuestionPackPayload:
    """Generate a validated QuestionPackPayload using structured LLM output and SymPy verification."""
    active_llm = llm if llm is not None else get_tutor_llm()
    structured_llm = active_llm.with_structured_output(_GeneratedQuestionPack)

    prompt = _build_generation_prompt(
        subject=subject,
        grade_level=grade_level,
        topic=topic,
        count=count,
        difficulty_min=difficulty_range[0],
        difficulty_max=difficulty_range[1],
        include_passage=include_passage,
    )

    raw_pack: Any = await structured_llm.ainvoke(
        [
            SystemMessage(
                content="You are an expert middle school curriculum and AMC 8 assessment author."
            ),
            HumanMessage(content=prompt),
        ]
    )
    generated = (
        raw_pack
        if isinstance(raw_pack, _GeneratedQuestionPack)
        else _GeneratedQuestionPack.model_validate(raw_pack)
    )

    verified_questions: list[ImportQuestionItem] = []
    rejection_reasons: list[str] = []

    for idx, item in enumerate(generated.questions):
        if subject == Subject.AMC_MATH:
            ok, reason = _verify_math_item_with_reason(item)
            if not ok:
                msg = (
                    f"Question[{idx}] rejected ({reason}) | "
                    f"expr={item.sympy_verification_expr!r} | "
                    f"answer={item.correct_answer!r} | "
                    f"prompt={item.prompt_latex[:80]!r}"
                )
                logger.warning(msg)
                rejection_reasons.append(msg)
                continue

        try:
            verified_questions.append(
                ImportQuestionItem(
                    external_ref=item.external_ref,
                    subject=subject,
                    grade_level=grade_level,
                    topic=item.topic,
                    difficulty=item.difficulty,
                    question_type=item.question_type,
                    passage_ref=item.passage_ref,
                    prompt_latex=item.prompt_latex,
                    choices=item.choices,
                    correct_answer=item.correct_answer,
                    solution_steps=item.solution_steps,
                )
            )
        except Exception as exc:
            msg = (
                f"Question[{idx}] schema validation failed ({exc}) | "
                f"answer={item.correct_answer!r} | "
                f"prompt={item.prompt_latex[:80]!r}"
            )
            logger.warning(msg)
            rejection_reasons.append(msg)

    if not verified_questions:
        details = "; ".join(rejection_reasons) if rejection_reasons else "no items returned"
        raise ValueError(
            f"No generated questions passed SymPy/schema verification: {details}"
        )

    return QuestionPackPayload(
        pack_name=generated.pack_name,
        passages=generated.passages,
        questions=verified_questions,
    )
