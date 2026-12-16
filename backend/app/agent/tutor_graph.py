"""Stateful LangGraph workflow for the Grade-Aware Socratic Tutor."""

from __future__ import annotations

import os
from typing import Annotated, Any, Optional, TypedDict

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AnyMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition

from app.agent.tools import verify_student_math_step


class TutorState(TypedDict):
    """State passed through the Socratic tutor LangGraph workflow."""

    messages: Annotated[list[AnyMessage], add_messages]
    grade_level: int
    subject: str
    topic: str
    question_prompt: str
    passage_content: Optional[str]
    solution_steps: list[str]
    correct_answer: str
    prior_assistant_count: int
    hint_level: int
    student_draft: Optional[str]
    system_prompt: str


_GRADE_TONE_INSTRUCTIONS: dict[int, str] = {
    6: (
        "GRADE 6 TONE: Be warm, encouraging, and concrete. Use everyday analogies, "
        "short sentences, and avoid heavy technical jargon."
    ),
    7: (
        "GRADE 7 TONE: Use a balanced, structured reasoning style. Introduce formal "
        "pre-algebra or literary device terms with brief, clear reminders."
    ),
    8: (
        "GRADE 8 TONE: Be concise and analytical. Use formal AMC competition math "
        "terminology (such as prime factorization, modular arithmetic, similar triangles) "
        "or rhetorical and textual-evidence terms."
    ),
}


def build_system_prompt(
    *,
    grade_level: int,
    subject: str,
    topic: str,
    question_prompt: str,
    passage_content: str | None,
    solution_steps: list[str],
    correct_answer: str,
    hint_level: int,
    student_draft: str | None,
) -> str:
    """Construct the grade-calibrated, hint-tiered Socratic system prompt."""
    grade_tone = _GRADE_TONE_INSTRUCTIONS.get(
        grade_level, _GRADE_TONE_INSTRUCTIONS[7]
    )

    first_step = (
        solution_steps[0]
        if solution_steps
        else "Identify the core relationship in the problem."
    )

    if hint_level <= 1:
        hint_instruction = (
            "HINT TIER 1 (Conceptual Nudge): Point out the key concept, formula, "
            "or specific paragraph in the ELA passage to re-read. Do NOT show "
            "solution steps or calculations."
        )
    elif hint_level == 2:
        hint_instruction = (
            "HINT TIER 2 (Guided First Step): Reference this first step without "
            f"giving away the final answer: '{first_step}'. Ask the student a "
            "leading question so they perform the first step themselves."
        )
    else:
        hint_instruction = (
            "HINT TIER 3 (Parallel Worked Example): Walk through a SIMILAR "
            "problem with different numbers (for Math) or break down the exact "
            "elimination strategy (for ELA), stopping short of giving the answer "
            "to the student's actual question."
        )

    subject_persona = ""
    if subject == "SCIENCE":
        subject_persona = (
            "SCIENCE PERSONA: Emphasize the scientific method, identifying "
            "independent, dependent, and control variables, reading data tables or "
            "experimental scenarios carefully, and connecting concepts to everyday "
            "Grade 6-8 phenomena without giving the answer.\n"
        )
    elif subject == "SOCIAL_STUDIES":
        subject_persona = (
            "SOCIAL STUDIES PERSONA: Emphasize historical context, cause-and-effect "
            "reasoning, civics and geography concepts, and citing evidence directly "
            "from primary source excerpts without giving the answer.\n"
        )

    passage_block = (
        f"\nREADING PASSAGE:\n{passage_content}\n" if passage_content else ""
    )
    draft_block = (
        f"\nSTUDENT CURRENT DRAFT ANSWER: {student_draft}\n"
        if student_draft
        else ""
    )
    tool_instruction = (
        "\nIf the student proposes an intermediate math expression or algebraic "
        "simplification, call `verify_student_math_step` to check it "
        "deterministically instead of doing mental math."
        if subject in {"AMC_MATH", "SCIENCE"}
        else ""
    )

    return (
        "You are ClueCraft AI, a Socratic middle school tutor.\n"
        f"SUBJECT: {subject} | TOPIC: {topic} | GRADE: {grade_level}\n"
        f"{grade_tone}\n"
        f"{subject_persona}"
        f"{hint_instruction}\n"
        "HARD GUARDRAIL: NEVER output, reveal, or confirm the final answer "
        f"('{correct_answer}') or the final choice letter/number directly. "
        "Guide the student to discover it.\n"
        f"QUESTION:\n{question_prompt}\n"
        f"{passage_block}"
        f"{draft_block}"
        f"{tool_instruction}"
    ).strip()


def get_tutor_llm() -> BaseChatModel:
    """Instantiate the configured LangChain chat model via provider factory."""
    provider = os.getenv("TUTOR_LLM_PROVIDER", "").strip().lower()

    if provider == "anthropic" or (not provider and os.getenv("ANTHROPIC_API_KEY")):
        from langchain_anthropic import ChatAnthropic

        model = os.getenv("TUTOR_MODEL") or "claude-haiku-4-5-20251001"
        return ChatAnthropic(model=model, temperature=0.3)

    if provider == "google_genai" or (not provider and os.getenv("GOOGLE_API_KEY")):
        from langchain_google_genai import ChatGoogleGenerativeAI

        model = os.getenv("TUTOR_MODEL") or "gemini-2.0-flash"
        return ChatGoogleGenerativeAI(model=model, temperature=0.3)

    from langchain_openai import ChatOpenAI

    model = os.getenv("TUTOR_MODEL") or "gpt-4o"
    return ChatOpenAI(model=model, temperature=0.3)


def load_context_and_hint_tier(state: TutorState) -> dict[str, Any]:
    """Set progressive hint_level = min(3, prior_assistant_count + 1)."""
    prior_count = state.get("prior_assistant_count", 0)
    return {"hint_level": min(3, max(0, prior_count) + 1)}


def build_grade_prompt(state: TutorState) -> dict[str, Any]:
    """Build the grade-calibrated, hint-tiered system prompt."""
    prompt = build_system_prompt(
        grade_level=state["grade_level"],
        subject=state["subject"],
        topic=state["topic"],
        question_prompt=state["question_prompt"],
        passage_content=state.get("passage_content"),
        solution_steps=state.get("solution_steps", []),
        correct_answer=state["correct_answer"],
        hint_level=state["hint_level"],
        student_draft=state.get("student_draft"),
    )
    return {"system_prompt": prompt}


def build_tutor_graph(llm: BaseChatModel | None = None):
    """Compile the stateful LangGraph Socratic tutor workflow."""

    async def tutor_agent_node(state: TutorState) -> dict[str, Any]:
        active_llm = llm if llm is not None else get_tutor_llm()
        if state["subject"] in {"AMC_MATH", "SCIENCE"} and hasattr(
            active_llm, "bind_tools"
        ):
            runnable = active_llm.bind_tools([verify_student_math_step])
        else:
            runnable = active_llm

        messages_with_system = [
            SystemMessage(content=state["system_prompt"]),
            *state["messages"],
        ]
        response = await runnable.ainvoke(messages_with_system)
        return {"messages": [response]}

    graph = StateGraph(TutorState)
    graph.add_node("load_context_and_hint_tier", load_context_and_hint_tier)
    graph.add_node("build_grade_prompt", build_grade_prompt)
    graph.add_node("tutor_agent_node", tutor_agent_node)
    graph.add_node("tools", ToolNode([verify_student_math_step]))

    graph.add_edge(START, "load_context_and_hint_tier")
    graph.add_edge("load_context_and_hint_tier", "build_grade_prompt")
    graph.add_edge("build_grade_prompt", "tutor_agent_node")
    graph.add_conditional_edges("tutor_agent_node", tools_condition)
    graph.add_edge("tools", "tutor_agent_node")

    return graph.compile()
