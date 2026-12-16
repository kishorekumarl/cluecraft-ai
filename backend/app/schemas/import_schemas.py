"""Pydantic v2 schemas for bulk question pack import and AI generation."""

from __future__ import annotations

import hashlib
from typing import Literal

from pydantic import BaseModel, Field, model_validator
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

from app.db.models import QuestionType, Subject

_SYMPY_TRANSFORMATIONS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)


class ImportChoiceItem(BaseModel):
    """Single multiple-choice option in an import pack."""

    label: Literal["A", "B", "C", "D", "E"]
    text: str = Field(..., min_length=1)


class ImportPassageItem(BaseModel):
    """Validated reading passage or scenario in an import pack."""

    external_ref: str = Field(..., min_length=1, max_length=120)
    title: str = Field(..., min_length=3, max_length=255)
    content: str = Field(..., min_length=50)
    grade_level: Literal[6, 7, 8]
    lexile_band: str | None = Field(default=None, max_length=64)


class ImportQuestionItem(BaseModel):
    """Validated question item with strict choice, SymPy, and hint-step rules."""

    external_ref: str | None = Field(default=None, max_length=120)
    subject: Subject
    grade_level: Literal[6, 7, 8]
    topic: str = Field(..., min_length=1, max_length=120)
    difficulty: int = Field(..., ge=1, le=5)
    question_type: QuestionType
    passage_ref: str | None = Field(default=None, max_length=120)
    prompt_latex: str = Field(..., min_length=10)
    choices: list[ImportChoiceItem] | None = None
    correct_answer: str = Field(..., min_length=1, max_length=255)
    solution_steps: list[str] = Field(..., min_length=2)

    @model_validator(mode="after")
    def validate_question_constraints(self) -> "ImportQuestionItem":
        if not self.external_ref:
            digest = hashlib.sha256(
                f"{self.subject.value}|{self.grade_level}|{self.prompt_latex}".encode(
                    "utf-8"
                )
            ).hexdigest()[:16]
            self.external_ref = f"q_{digest}"

        if self.question_type == QuestionType.MULTIPLE_CHOICE:
            if not self.choices or not (4 <= len(self.choices) <= 5):
                raise ValueError(
                    "MULTIPLE_CHOICE questions must have 4 or 5 choices."
                )
            labels = [c.label for c in self.choices]
            if len(set(labels)) != len(labels):
                raise ValueError("Choice labels must be distinct.")
            if self.correct_answer not in labels:
                raise ValueError(
                    f"correct_answer '{self.correct_answer}' must match one of {labels}."
                )
        else:
            if self.choices is not None:
                raise ValueError(
                    "NUMERIC_INPUT questions must have choices=None."
                )
            if self.subject == Subject.AMC_MATH:
                try:
                    parse_expr(
                        self.correct_answer.strip(),
                        transformations=_SYMPY_TRANSFORMATIONS,
                    )
                except Exception as exc:
                    raise ValueError(
                        f"AMC_MATH NUMERIC_INPUT correct_answer '{self.correct_answer}' "
                        f"must parse cleanly with SymPy: {exc}"
                    ) from exc

        return self


class QuestionPackPayload(BaseModel):
    """Structured question pack containing optional passages and >=1 questions."""

    pack_name: str = Field(..., min_length=1, max_length=120)
    passages: list[ImportPassageItem] = Field(default_factory=list)
    questions: list[ImportQuestionItem] = Field(..., min_length=1)


class ImportReportResponse(BaseModel):
    """Summary report returned after validating or importing a question pack."""

    pack_name: str
    passages_inserted: int = 0
    passages_skipped: int = 0
    questions_inserted: int = 0
    questions_skipped: int = 0
    errors: list[str] = Field(default_factory=list)


class GeneratePackRequest(BaseModel):
    """Request parameters for AI question pack generation."""

    subject: Subject
    grade_level: Literal[6, 7, 8]
    topic: str = Field(..., min_length=1, max_length=120)
    count: int = Field(default=5, ge=1, le=15)
    difficulty_min: int = Field(default=1, ge=1, le=5)
    difficulty_max: int = Field(default=5, ge=1, le=5)
    include_passage: bool = False
