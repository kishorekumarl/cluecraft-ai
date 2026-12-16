"""Subject Registry and deterministic grading services."""

from __future__ import annotations

from abc import ABC, abstractmethod

from sympy import simplify
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

from app.db.models import Question, QuestionType, Subject

_SYMPY_TRANSFORMATIONS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)


def _normalize_text(value: str) -> str:
    return value.strip().lower()


class BaseSubjectGrader(ABC):
    """Abstract base grader for a subject."""

    @abstractmethod
    def grade(self, question: Question, student_answer: str) -> bool:
        """Return True if student_answer is equivalent to question.correct_answer."""


class ELAGrader(BaseSubjectGrader):
    """Deterministic grader for English Language Arts questions."""

    def grade(self, question: Question, student_answer: str) -> bool:
        return _normalize_text(student_answer) == _normalize_text(
            question.correct_answer
        )


class AMCMathGrader(BaseSubjectGrader):
    """Deterministic grader for AMC Math supporting symbolic equivalence."""

    def grade(self, question: Question, student_answer: str) -> bool:
        if question.question_type == QuestionType.MULTIPLE_CHOICE:
            return _normalize_text(student_answer) == _normalize_text(
                question.correct_answer
            )

        return self._grade_numeric_or_symbolic(
            student_answer=student_answer,
            correct_answer=question.correct_answer,
        )

    def _grade_numeric_or_symbolic(
        self, student_answer: str, correct_answer: str
    ) -> bool:
        cleaned_student = student_answer.strip()
        cleaned_correct = correct_answer.strip()
        if not cleaned_student:
            return False

        try:
            student_expr = parse_expr(
                cleaned_student, transformations=_SYMPY_TRANSFORMATIONS
            )
            correct_expr = parse_expr(
                cleaned_correct, transformations=_SYMPY_TRANSFORMATIONS
            )
            diff = simplify(student_expr - correct_expr)
            if diff == 0 or diff.equals(0) is True:
                return True
            if diff.is_number:
                return abs(complex(diff.evalf())) < 1e-9
            return False
        except Exception:
            return _normalize_text(cleaned_student) == _normalize_text(cleaned_correct)


class ScienceGrader(BaseSubjectGrader):
    """Deterministic grader for Science (multiple-choice and short-term/numeric)."""

    def grade(self, question: Question, student_answer: str) -> bool:
        return _normalize_text(student_answer) == _normalize_text(
            question.correct_answer
        )


class SocialStudiesGrader(BaseSubjectGrader):
    """Deterministic grader for Social Studies (multiple-choice and historical years/terms)."""

    def grade(self, question: Question, student_answer: str) -> bool:
        return _normalize_text(student_answer) == _normalize_text(
            question.correct_answer
        )


GRADER_REGISTRY: dict[Subject, BaseSubjectGrader] = {
    Subject.AMC_MATH: AMCMathGrader(),
    Subject.ELA: ELAGrader(),
    Subject.SCIENCE: ScienceGrader(),
    Subject.SOCIAL_STUDIES: SocialStudiesGrader(),
}


def get_grader(subject: Subject) -> BaseSubjectGrader:
    """Look up the registered grader for a subject."""
    grader = GRADER_REGISTRY.get(subject)
    if grader is None:
        raise ValueError(f"No grader registered for subject: {subject}")
    return grader
