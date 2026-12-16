"""LangChain tools for deterministic math step verification."""

from __future__ import annotations

from langchain_core.tools import tool
from sympy import simplify
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

_SYMPY_TRANSFORMATIONS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)


@tool
def verify_student_math_step(
    student_expression: str,
    target_expression: str,
) -> str:
    """Verify whether a student's intermediate math expression equals target_expression.

    Returns 'VALID_STEP', 'INVALID_STEP', or 'UNPARSEABLE'.
    """
    lhs_raw = student_expression.strip()
    rhs_raw = target_expression.strip()
    if not lhs_raw or not rhs_raw:
        return "UNPARSEABLE"

    try:
        lhs = parse_expr(lhs_raw, transformations=_SYMPY_TRANSFORMATIONS)
        rhs = parse_expr(rhs_raw, transformations=_SYMPY_TRANSFORMATIONS)
        diff = simplify(lhs - rhs)
        if diff == 0 or diff.equals(0) is True:
            return "VALID_STEP"
        if diff.is_number and abs(complex(diff.evalf())) < 1e-9:
            return "VALID_STEP"
        return "INVALID_STEP"
    except Exception:
        return "UNPARSEABLE"
