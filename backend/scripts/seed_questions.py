"""Idempotent async database seeder for ClueCraft AI.

Populates sample Grade 6-8 students, 15 AMC Math questions across Grades 6-8
and difficulties 1-5, and 2 ELA reading passages (Grade 6 informational text
and Grade 8 literary fiction) with 5 questions each.
"""

from __future__ import annotations

import asyncio
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

# Ensure `backend/` is importable when invoked as `python scripts/seed_questions.py`
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.models import Passage, Question, QuestionType, Subject, User
from app.db.schemas import PassageCreate, QuestionCreate, UserCreate
from app.db.session import AsyncSessionLocal, engine


@dataclass(frozen=True)
class SeedSummary:
    """Counts of newly created vs existing seed records."""

    users_created: int
    passages_created: int
    questions_created: int
    total_users: int
    total_passages: int
    total_questions: int


SEED_USERS: list[dict[str, Any]] = [
    {
        "email": "maya.chen.g6@cluecraft.edu",
        "full_name": "Maya Chen",
        "grade_level": 6,
    },
    {
        "email": "liam.patel.g7@cluecraft.edu",
        "full_name": "Liam Patel",
        "grade_level": 7,
    },
    {
        "email": "sofia.alvarez.g8@cluecraft.edu",
        "full_name": "Sofia Alvarez",
        "grade_level": 8,
    },
]


SEED_AMC_MATH_QUESTIONS: list[dict[str, Any]] = [
    # --- Grade 6 (Difficulties 1-5) ---
    {
        "subject": Subject.AMC_MATH,
        "grade_level": 6,
        "topic": "Number Theory",
        "difficulty": 1,
        "question_type": QuestionType.MULTIPLE_CHOICE,
        "prompt_latex": "What is the greatest common divisor (GCD) of $24$ and $36$?",
        "choices": [
            {"label": "A", "text": "$4$"},
            {"label": "B", "text": "$6$"},
            {"label": "C", "text": "$12$"},
            {"label": "D", "text": "$18$"},
            {"label": "E", "text": "$72$"},
        ],
        "correct_answer": "C",
        "solution_steps": [
            "Write each number as a product of prime factors: $24 = 2^3 \\times 3$ and $36 = 2^2 \\times 3^2$.",
            "Take the smallest power of each shared prime factor: $2^2$ and $3^1$.",
            "Multiply those shared factors together: $2^2 \\times 3 = 4 \\times 3 = 12$.",
        ],
    },
    {
        "subject": Subject.AMC_MATH,
        "grade_level": 6,
        "topic": "Algebra",
        "difficulty": 2,
        "question_type": QuestionType.NUMERIC_INPUT,
        "prompt_latex": "If $3x + 7 = 25$, what is the value of $2x - 1$?",
        "choices": None,
        "correct_answer": "11",
        "solution_steps": [
            "Subtract $7$ from both sides of $3x + 7 = 25$ to get $3x = 18$.",
            "Divide both sides by $3$ to find $x = 6$.",
            "Substitute $x = 6$ into the target expression: $2(6) - 1 = 12 - 1 = 11$.",
        ],
    },
    {
        "subject": Subject.AMC_MATH,
        "grade_level": 6,
        "topic": "Geometry",
        "difficulty": 3,
        "question_type": QuestionType.MULTIPLE_CHOICE,
        "prompt_latex": (
            "A rectangle has a perimeter of $34\\text{ cm}$ and a length of $11\\text{ cm}$. "
            "What is its area in square centimeters?"
        ),
        "choices": [
            {"label": "A", "text": "$44$"},
            {"label": "B", "text": "$55$"},
            {"label": "C", "text": "$66$"},
            {"label": "D", "text": "$77$"},
            {"label": "E", "text": "$121$"},
        ],
        "correct_answer": "C",
        "solution_steps": [
            "Use the perimeter formula $P = 2(l + w)$: $34 = 2(11 + w)$.",
            "Divide by $2$ to get $17 = 11 + w$, so the width is $w = 6\\text{ cm}$.",
            "Compute the area: $A = l \\times w = 11 \\times 6 = 66\\text{ cm}^2$.",
        ],
    },
    {
        "subject": Subject.AMC_MATH,
        "grade_level": 6,
        "topic": "Combinatorics",
        "difficulty": 4,
        "question_type": QuestionType.MULTIPLE_CHOICE,
        "prompt_latex": (
            "How many distinct $3$-digit positive integers can be formed using the digits "
            "$1, 2, 3,$ and $4$ if no digit may be repeated?"
        ),
        "choices": [
            {"label": "A", "text": "$12$"},
            {"label": "B", "text": "$16$"},
            {"label": "C", "text": "$24$"},
            {"label": "D", "text": "$48$"},
            {"label": "E", "text": "$64$"},
        ],
        "correct_answer": "C",
        "solution_steps": [
            "Choose the hundreds digit first: there are $4$ available digits ($1, 2, 3,$ or $4$).",
            "Choose the tens digit from the remaining $3$ digits, then the units digit from the remaining $2$ digits.",
            "Multiply the choices by the Fundamental Counting Principle: $4 \\times 3 \\times 2 = 24$.",
        ],
    },
    {
        "subject": Subject.AMC_MATH,
        "grade_level": 6,
        "topic": "Number Theory",
        "difficulty": 5,
        "question_type": QuestionType.NUMERIC_INPUT,
        "prompt_latex": (
            "What is the smallest positive integer greater than $1$ that leaves a remainder "
            "of $1$ when divided by $4$, by $5$, and by $6$?"
        ),
        "choices": None,
        "correct_answer": "61",
        "solution_steps": [
            "If an integer $n > 1$ leaves remainder $1$ upon division by $4, 5,$ and $6$, then $n - 1$ is a positive common multiple of $4, 5,$ and $6$.",
            "Find the least common multiple: $\\operatorname{lcm}(4, 5, 6) = 2^2 \\times 3 \\times 5 = 60$.",
            "Add $1$ back to get the smallest such integer: $n = 60 + 1 = 61$.",
        ],
    },
    # --- Grade 7 (Difficulties 1-5) ---
    {
        "subject": Subject.AMC_MATH,
        "grade_level": 7,
        "topic": "Algebra",
        "difficulty": 1,
        "question_type": QuestionType.MULTIPLE_CHOICE,
        "prompt_latex": (
            "A jacket originally priced at $\\$80$ is discounted by $25\\%$. "
            "What is the sale price of the jacket?"
        ),
        "choices": [
            {"label": "A", "text": "$\\$20$"},
            {"label": "B", "text": "$\\$55$"},
            {"label": "C", "text": "$\\$60$"},
            {"label": "D", "text": "$\\$64$"},
            {"label": "E", "text": "$\\$75$"},
        ],
        "correct_answer": "C",
        "solution_steps": [
            "Calculate $25\\%$ of $\\$80$: $0.25 \\times 80 = \\$20$.",
            "Subtract the discount from the original price: $\\$80 - \\$20 = \\$60$.",
            "Alternatively, multiply directly by the remaining $75\\%$: $0.75 \\times 80 = \\$60$.",
        ],
    },
    {
        "subject": Subject.AMC_MATH,
        "grade_level": 7,
        "topic": "Geometry",
        "difficulty": 2,
        "question_type": QuestionType.NUMERIC_INPUT,
        "prompt_latex": (
            "In $\\triangle ABC$, $\\angle A = 48^\\circ$ and $\\angle B = 67^\\circ$. "
            "What is the degree measure of $\\angle C$?"
        ),
        "choices": None,
        "correct_answer": "65",
        "solution_steps": [
            "Recall that the interior angles of any triangle sum to $180^\\circ$.",
            "Add the two known angles: $48^\\circ + 67^\\circ = 115^\\circ$.",
            "Subtract from $180^\\circ$ to find $\\angle C = 180^\\circ - 115^\\circ = 65^\\circ$.",
        ],
    },
    {
        "subject": Subject.AMC_MATH,
        "grade_level": 7,
        "topic": "Combinatorics",
        "difficulty": 3,
        "question_type": QuestionType.MULTIPLE_CHOICE,
        "prompt_latex": (
            "A bag contains $4$ red marbles and $6$ blue marbles. If two marbles are drawn "
            "at random without replacement, what is the probability that both marbles are red?"
        ),
        "choices": [
            {"label": "A", "text": "$\\frac{1}{15}$"},
            {"label": "B", "text": "$\\frac{2}{15}$"},
            {"label": "C", "text": "$\\frac{4}{25}$"},
            {"label": "D", "text": "$\\frac{1}{5}$"},
            {"label": "E", "text": "$\\frac{2}{5}$"},
        ],
        "correct_answer": "B",
        "solution_steps": [
            "On the first draw, there are $4$ red marbles out of $10$ total, giving probability $\\frac{4}{10} = \\frac{2}{5}$.",
            "Without replacement, $3$ red marbles and $9$ total marbles remain, giving $\\frac{3}{9} = \\frac{1}{3}$ on the second draw.",
            "Multiply the probabilities: $\\frac{2}{5} \\times \\frac{1}{3} = \\frac{2}{15}$.",
        ],
    },
    {
        "subject": Subject.AMC_MATH,
        "grade_level": 7,
        "topic": "Number Theory",
        "difficulty": 4,
        "question_type": QuestionType.MULTIPLE_CHOICE,
        "prompt_latex": "How many positive integer divisors does $72$ have?",
        "choices": [
            {"label": "A", "text": "$8$"},
            {"label": "B", "text": "$10$"},
            {"label": "C", "text": "$12$"},
            {"label": "D", "text": "$14$"},
            {"label": "E", "text": "$16$"},
        ],
        "correct_answer": "C",
        "solution_steps": [
            "Find the prime factorization of $72$: $72 = 8 \\times 9 = 2^3 \\times 3^2$.",
            "Any positive divisor has the form $2^a \\times 3^b$ with $0 \\le a \\le 3$ ($4$ choices) and $0 \\le b \\le 2$ ($3$ choices).",
            "Multiply the number of exponent choices: $(3 + 1)(2 + 1) = 4 \\times 3 = 12$.",
        ],
    },
    {
        "subject": Subject.AMC_MATH,
        "grade_level": 7,
        "topic": "Algebra",
        "difficulty": 5,
        "question_type": QuestionType.NUMERIC_INPUT,
        "prompt_latex": (
            "Maya bikes from home to the library at $15\\text{ mph}$ and returns home along "
            "the exact same route at $10\\text{ mph}$. What is her average speed for the "
            "entire round trip, in miles per hour?"
        ),
        "choices": None,
        "correct_answer": "12",
        "solution_steps": [
            "Choose a convenient one-way distance, such as $d = 30\\text{ miles}$ (the LCM of $15$ and $10$).",
            "Compute the travel times: $\\frac{30}{15} = 2\\text{ hours}$ going and $\\frac{30}{10} = 3\\text{ hours}$ returning, for $5\\text{ hours}$ total.",
            "Divide total distance by total time: $\\frac{30 + 30}{5} = \\frac{60}{5} = 12\\text{ mph}$.",
        ],
    },
    # --- Grade 8 (Difficulties 1-5) ---
    {
        "subject": Subject.AMC_MATH,
        "grade_level": 8,
        "topic": "Geometry",
        "difficulty": 1,
        "question_type": QuestionType.MULTIPLE_CHOICE,
        "prompt_latex": (
            "A right triangle has legs of length $5\\text{ cm}$ and $12\\text{ cm}$. "
            "What is the length of its hypotenuse in centimeters?"
        ),
        "choices": [
            {"label": "A", "text": "$13$"},
            {"label": "B", "text": "$14$"},
            {"label": "C", "text": "$15$"},
            {"label": "D", "text": "$17$"},
            {"label": "E", "text": "$60$"},
        ],
        "correct_answer": "A",
        "solution_steps": [
            "Apply the Pythagorean theorem: $c^2 = a^2 + b^2 = 5^2 + 12^2$.",
            "Evaluate the sum of squares: $25 + 144 = 169$.",
            "Take the positive square root: $c = \\sqrt{169} = 13\\text{ cm}$.",
        ],
    },
    {
        "subject": Subject.AMC_MATH,
        "grade_level": 8,
        "topic": "Number Theory",
        "difficulty": 2,
        "question_type": QuestionType.NUMERIC_INPUT,
        "prompt_latex": "What is the units (ones) digit of $7^{2026}$?",
        "choices": None,
        "correct_answer": "9",
        "solution_steps": [
            "List the units digits of powers of $7$: $7^1 \\to 7$, $7^2 \\to 9$, $7^3 \\to 3$, $7^4 \\to 1$, after which the cycle of length $4$ repeats.",
            "Divide the exponent $2026$ by $4$: $2026 = 4 \\times 506 + 2$, leaving a remainder of $2$.",
            "Match remainder $2$ to the cycle: $7^{2026}$ has the same units digit as $7^2 = 49$, which is $9$.",
        ],
    },
    {
        "subject": Subject.AMC_MATH,
        "grade_level": 8,
        "topic": "Combinatorics",
        "difficulty": 3,
        "question_type": QuestionType.MULTIPLE_CHOICE,
        "prompt_latex": (
            "From a math club of $8$ students, how many different $3$-person committees "
            "can be chosen?"
        ),
        "choices": [
            {"label": "A", "text": "$24$"},
            {"label": "B", "text": "$48$"},
            {"label": "C", "text": "$56$"},
            {"label": "D", "text": "$112$"},
            {"label": "E", "text": "$336$"},
        ],
        "correct_answer": "C",
        "solution_steps": [
            "Since order on a committee does not matter, count combinations using $\\binom{8}{3}$.",
            "Write out the combination formula: $\\binom{8}{3} = \\frac{8 \\times 7 \\times 6}{3 \\times 2 \\times 1}$.",
            "Cancel $3 \\times 2 = 6$ in the denominator with $6$ in the numerator, leaving $8 \\times 7 = 56$.",
        ],
    },
    {
        "subject": Subject.AMC_MATH,
        "grade_level": 8,
        "topic": "Algebra",
        "difficulty": 4,
        "question_type": QuestionType.MULTIPLE_CHOICE,
        "prompt_latex": (
            "If $x + y = 10$ and $xy = 21$, what is the value of $x^2 + y^2$?"
        ),
        "choices": [
            {"label": "A", "text": "$42$"},
            {"label": "B", "text": "$58$"},
            {"label": "C", "text": "$79$"},
            {"label": "D", "text": "$100$"},
            {"label": "E", "text": "$121$"},
        ],
        "correct_answer": "B",
        "solution_steps": [
            "Square both sides of $x + y = 10$: $(x + y)^2 = x^2 + 2xy + y^2 = 100$.",
            "Substitute $xy = 21$ into the expanded equation: $x^2 + 2(21) + y^2 = 100$.",
            "Subtract $42$ from both sides to obtain $x^2 + y^2 = 100 - 42 = 58$.",
        ],
    },
    {
        "subject": Subject.AMC_MATH,
        "grade_level": 8,
        "topic": "Geometry",
        "difficulty": 5,
        "question_type": QuestionType.NUMERIC_INPUT,
        "prompt_latex": (
            "In rectangle $ABCD$, $AB = 12$ and $BC = 6$. Point $E$ is the midpoint of "
            "side $CD$, and point $F$ is the midpoint of side $AD$. What is the area of "
            "$\\triangle BEF$?"
        ),
        "choices": None,
        "correct_answer": "27",
        "solution_steps": [
            "Find the area of rectangle $ABCD$: $12 \\times 6 = 72$.",
            "Compute the areas of the three outer right triangles: $\\text{Area}(\\triangle ABF) = \\frac{1}{2}(12)(3) = 18$, $\\text{Area}(\\triangle BCE) = \\frac{1}{2}(6)(6) = 18$, and $\\text{Area}(\\triangle DEF) = \\frac{1}{2}(6)(3) = 9$.",
            "Subtract the three outer triangles from the rectangle: $\\text{Area}(\\triangle BEF) = 72 - (18 + 18 + 9) = 27$.",
        ],
    },
]


SEED_ELA_PASSAGES_AND_QUESTIONS: list[dict[str, Any]] = [
    {
        "passage": {
            "title": "Cities Without Sunlight: Life Around Hydrothermal Vents",
            "grade_level": 6,
            "lexile_band": "920L-1010L",
            "content": (
                "More than two miles beneath the Pacific Ocean, sunlight never reaches the "
                "seafloor. For decades, scientists assumed that such frigid, pitch-black "
                "depths could support only sparse scavengers feeding on scraps drifting down "
                "from sunlit surface waters. In 1977, however, researchers aboard the "
                "submersible Alvin discovered towering mineral chimneys—now called "
                "hydrothermal vents—gushing superheated, chemical-rich water from cracks in "
                "Earth's crust.\n\n"
                "Around these vents thrived dense colonies of giant tubeworms, ghost-white "
                "crabs, and pale clams. Instead of relying on photosynthesis, which uses "
                "sunlight to make food, microbes living near the vents perform "
                "chemosynthesis. These microscopic organisms convert hydrogen sulfide—a "
                "compound toxic to most surface life—into usable energy, forming the base of "
                "an entire food web independent of the sun.\n\n"
                "Giant tubeworms, for example, have neither mouths nor digestive tracts. "
                "Instead, they house billions of chemosynthetic bacteria inside a specialized "
                "organ called a trophosome. By absorbing oxygen from seawater and hydrogen "
                "sulfide from vent plumes, the worm supplies raw materials to its internal "
                "partners, and the bacteria nourish the worm in return. This mutualistic "
                "partnership showed biologists that life can flourish wherever energy and "
                "liquid water meet, reshaping how scientists search for life on icy moons "
                "beyond Earth."
            ),
        },
        "questions": [
            {
                "topic": "Reading Comprehension",
                "difficulty": 1,
                "question_type": QuestionType.MULTIPLE_CHOICE,
                "prompt_latex": (
                    "According to the passage, what did scientists discover near "
                    "hydrothermal vents in 1977?"
                ),
                "choices": [
                    {"label": "A", "text": "Underwater forests growing with faint sunlight"},
                    {"label": "B", "text": "Thriving ecosystems powered by chemical energy rather than sunlight"},
                    {"label": "C", "text": "Ancient shipwrecks preserved in freezing ocean water"},
                    {"label": "D", "text": "Migrating whales that nest along ocean trenches"},
                ],
                "correct_answer": "B",
                "solution_steps": [
                    "Locate the 1977 discovery in paragraphs 1 and 2 of the passage.",
                    "Notice that researchers found dense colonies of tubeworms, crabs, and clams surviving without sunlight via chemosynthesis.",
                    "Match this directly to Choice B.",
                ],
            },
            {
                "topic": "Vocabulary in Context",
                "difficulty": 2,
                "question_type": QuestionType.MULTIPLE_CHOICE,
                "prompt_latex": (
                    "In paragraph 1, the word **sparse** most nearly means:"
                ),
                "choices": [
                    {"label": "A", "text": "thinly scattered"},
                    {"label": "B", "text": "dangerously aggressive"},
                    {"label": "C", "text": "brightly colored"},
                    {"label": "D", "text": "rapidly reproducing"},
                ],
                "correct_answer": "A",
                "solution_steps": [
                    "Re-read the sentence in paragraph 1: scientists assumed the depths could support 'only sparse scavengers feeding on scraps'.",
                    "The contrast with 'thrived dense colonies' in paragraph 2 signals that 'sparse' is the opposite of dense.",
                    "Therefore, 'thinly scattered' (Choice A) best captures the meaning.",
                ],
            },
            {
                "topic": "Grammar",
                "difficulty": 3,
                "question_type": QuestionType.MULTIPLE_CHOICE,
                "prompt_latex": (
                    "Which revision best combines the following ideas while preserving "
                    "correct punctuation?\n\n"
                    "*Giant tubeworms have no mouths. They rely on internal bacteria for food.*"
                ),
                "choices": [
                    {"label": "A", "text": "Giant tubeworms have no mouths, they rely on internal bacteria for food."},
                    {"label": "B", "text": "Because giant tubeworms have no mouths; they rely on internal bacteria for food."},
                    {"label": "C", "text": "Because giant tubeworms have no mouths, they rely on internal bacteria for food."},
                    {"label": "D", "text": "Giant tubeworms having no mouths and relying on internal bacteria for food."},
                ],
                "correct_answer": "C",
                "solution_steps": [
                    "Check Choice A: joining two independent clauses with only a comma creates a comma splice.",
                    "Check Choice B and D: a semicolon cannot follow a dependent clause, and Choice D lacks a main finite verb.",
                    "Choice C uses the subordinating conjunction 'Because' with a comma before the independent clause, forming a grammatically complete complex sentence.",
                ],
            },
            {
                "topic": "Reading Comprehension",
                "difficulty": 4,
                "question_type": QuestionType.MULTIPLE_CHOICE,
                "prompt_latex": (
                    "How does the relationship between giant tubeworms and their internal "
                    "bacteria illustrate **mutualism**?"
                ),
                "choices": [
                    {"label": "A", "text": "The bacteria harm the tubeworm but protect it from crabs."},
                    {"label": "B", "text": "The tubeworm supplies chemicals the bacteria need, and the bacteria produce food for the tubeworm."},
                    {"label": "C", "text": "Both organisms compete for scraps drifting down from the ocean surface."},
                    {"label": "D", "text": "The tubeworm digests the bacteria whenever vent plumes cool down."},
                ],
                "correct_answer": "B",
                "solution_steps": [
                    "Review paragraph 3, which describes the trophosome and the 'mutualistic partnership'.",
                    "Identify what each partner gives: the worm supplies oxygen and hydrogen sulfide, and the bacteria nourish the worm in return.",
                    "Select Choice B, which accurately states both sides of this mutually beneficial exchange.",
                ],
            },
            {
                "topic": "Reading Comprehension",
                "difficulty": 5,
                "question_type": QuestionType.MULTIPLE_CHOICE,
                "prompt_latex": (
                    "Why does the author mention 'icy moons beyond Earth' in the final sentence?"
                ),
                "choices": [
                    {"label": "A", "text": "To argue that deep-sea tubeworms originally arrived on meteorites"},
                    {"label": "B", "text": "To warn that hydrothermal vents could freeze if Earth's oceans cool"},
                    {"label": "C", "text": "To show how discovering sunless ecosystems broadened the criteria for where extraterrestrial life might exist"},
                    {"label": "D", "text": "To explain why submersibles like Alvin are also used in space exploration"},
                ],
                "correct_answer": "C",
                "solution_steps": [
                    "Examine how the final sentence connects the vent discovery to astrobiology ('wherever energy and liquid water meet').",
                    "Because vent ecosystems prove life does not require sunlight, subsurface oceans on icy moons become plausible habitats.",
                    "Choice C captures this broader scientific implication without overstating the text.",
                ],
            },
        ],
    },
    {
        "passage": {
            "title": "The Brass Chronometer",
            "grade_level": 8,
            "lexile_band": "1050L-1150L",
            "content": (
                "The rain tapped a hesitant rhythm against the tall leaded windows of Uncle "
                "Arthur's workshop as Clara turned the brass chronometer in her hands. On the "
                "workbench lay dozens of disassembled escapements, each tinier than a beetle's "
                "wing, arranged in neat velvet trays. Arthur rarely allowed anyone to touch "
                "the ship's clock; its dial was scarred with salt stains from a voyage she had "
                "only heard about in fragments.\n\n"
                "\"Listen before you look for what is broken,\" Arthur said without raising "
                "his eyes from the lathe. \"Most people force a stiff gear when all it asks for "
                "is patience.\"\n\n"
                "Clara held the casing closer to her ear. Beneath the steady drumming of the "
                "storm, the balance wheel offered three crisp ticks, faltered with a metallic "
                "sigh, and fell silent. She traced the hairline crack along the bezel, "
                "realizing for the first time that the chronometer was not merely an heirloom "
                "kept out of nostalgia. A faint engraving circled the back plate: *Latitude "
                "held, harbor found—1894*. Arthur kept the instrument silent not because he had "
                "forgotten how to mend it, she understood suddenly, but because repairing it "
                "meant closing the last chapter of his brother's sea log."
            ),
        },
        "questions": [
            {
                "topic": "Reading Comprehension",
                "difficulty": 1,
                "question_type": QuestionType.MULTIPLE_CHOICE,
                "prompt_latex": (
                    "Where does the scene take place, and what object is Clara examining?"
                ),
                "choices": [
                    {"label": "A", "text": "On a docked ship, inspecting a torn sail"},
                    {"label": "B", "text": "In Uncle Arthur's workshop, examining a brass chronometer"},
                    {"label": "C", "text": "In a city museum, studying a wooden compass"},
                    {"label": "D", "text": "Inside a lighthouse, repairing a broken lantern"},
                ],
                "correct_answer": "B",
                "solution_steps": [
                    "Check the opening sentence of paragraph 1 for setting and key details.",
                    "Clara is in 'Uncle Arthur's workshop' holding 'the brass chronometer'.",
                    "Choice B directly matches both the setting and the object.",
                ],
            },
            {
                "topic": "Vocabulary in Context",
                "difficulty": 2,
                "question_type": QuestionType.MULTIPLE_CHOICE,
                "prompt_latex": (
                    "In paragraph 3, when the balance wheel **faltered**, it:"
                ),
                "choices": [
                    {"label": "A", "text": "accelerated rapidly"},
                    {"label": "B", "text": "shone brightly"},
                    {"label": "C", "text": "stumbled or lost steady momentum"},
                    {"label": "D", "text": "shattered into pieces"},
                ],
                "correct_answer": "C",
                "solution_steps": [
                    "Read the sequence of actions in paragraph 3: 'offered three crisp ticks, faltered with a metallic sigh, and fell silent.'",
                    "The transition from steady ticks to silence indicates weakening and hesitation.",
                    "Choice C accurately defines 'faltered' in this context.",
                ],
            },
            {
                "topic": "Grammar",
                "difficulty": 3,
                "question_type": QuestionType.MULTIPLE_CHOICE,
                "prompt_latex": (
                    "In the sentence *\"On the workbench lay dozens of disassembled "
                    "escapements, each tinier than a beetle's wing, arranged in neat velvet "
                    "trays,\"* what is the grammatical subject of the main verb **lay**?"
                ),
                "choices": [
                    {"label": "A", "text": "workbench"},
                    {"label": "B", "text": "dozens (of disassembled escapements)"},
                    {"label": "C", "text": "beetle's wing"},
                    {"label": "D", "text": "velvet trays"},
                ],
                "correct_answer": "B",
                "solution_steps": [
                    "Notice the inverted sentence order beginning with the prepositional phrase 'On the workbench'.",
                    "Ask who or what 'lay' on the workbench: 'dozens of disassembled escapements'.",
                    "Therefore, 'dozens' (Choice B) is the subject, which agrees with the plural past-tense verb 'lay'.",
                ],
            },
            {
                "topic": "Reading Comprehension",
                "difficulty": 4,
                "question_type": QuestionType.MULTIPLE_CHOICE,
                "prompt_latex": (
                    "What does Uncle Arthur's advice—*\"Listen before you look for what is "
                    "broken\"*—reveal about his approach to both clockmaking and life?"
                ),
                "choices": [
                    {"label": "A", "text": "He prefers replacing old parts rather than diagnosing small flaws."},
                    {"label": "B", "text": "He values careful observation and patience over hasty intervention."},
                    {"label": "C", "text": "He doubts Clara has the skill to ever use a lathe."},
                    {"label": "D", "text": "He believes broken instruments should remain untouched forever."},
                ],
                "correct_answer": "B",
                "solution_steps": [
                    "Read Arthur's second sentence immediately following the quote: 'Most people force a stiff gear when all it asks for is patience.'",
                    "His comment contrasts forcing a fix with attentive listening and patience.",
                    "Choice B best summarizes this principle.",
                ],
            },
            {
                "topic": "Reading Comprehension",
                "difficulty": 5,
                "question_type": QuestionType.MULTIPLE_CHOICE,
                "prompt_latex": (
                    "Based on the final sentence, why has Uncle Arthur left the chronometer "
                    "unrepaired?"
                ),
                "choices": [
                    {"label": "A", "text": "Salt corrosion has made the internal gears impossible to replace."},
                    {"label": "B", "text": "Keeping the clock stopped preserves an emotional connection to his brother's final voyage."},
                    {"label": "C", "text": "He promised the ship's captain never to open the back plate."},
                    {"label": "D", "text": "He intends to sell the damaged heirloom once Clara finishes her apprenticeship."},
                ],
                "correct_answer": "B",
                "solution_steps": [
                    "Examine Clara's realization in the final sentence: Arthur has not forgotten how to mend it.",
                    "Instead, 'repairing it meant closing the last chapter of his brother's sea log', showing emotional reluctance to let go of that memory.",
                    "Choice B captures this nuanced psychological motivation.",
                ],
            },
        ],
    },
]


SEED_EXTRA_SUBJECT_BUNDLES: list[dict[str, Any]] = [
    {
        "subject": Subject.SCIENCE,
        "passage": {
            "title": "Pond Ecosystem Fertilizer Runoff Experiment",
            "grade_level": 7,
            "lexile_band": "950L-1050L",
            "content": (
                "A Grade 7 science class investigated how agricultural fertilizer runoff "
                "affects dissolved oxygen in freshwater ponds. Students prepared four "
                "identical 10-liter glass tanks filled with pond water, aquatic plants "
                "(Elodea), and equal populations of Daphnia (water fleas). Tank A received "
                "0 mL of liquid nitrogen-phosphorus fertilizer (control). Tank B received "
                "2 mL, Tank C received 5 mL, and Tank D received 10 mL. All four tanks "
                "were placed under the same grow-light schedule at 22°C for 14 days.\n\n"
                "By Day 7, Tanks C and D developed dense green algal blooms on the water "
                "surface, blocking sunlight from reaching the submerged Elodea. By Day 14, "
                "dissolved oxygen dropped from 8.4 mg/L (Day 1) to 8.2 mg/L in Tank A, "
                "7.1 mg/L in Tank B, 3.8 mg/L in Tank C, and 1.9 mg/L in Tank D."
            ),
        },
        "questions": [
            {
                "grade_level": 6,
                "topic": "Life Science",
                "difficulty": 1,
                "question_type": QuestionType.MULTIPLE_CHOICE,
                "prompt_latex": (
                    "In the pond experiment, which tank served as the **control group**?"
                ),
                "choices": [
                    {"label": "A", "text": "Tank A (0 mL fertilizer)"},
                    {"label": "B", "text": "Tank B (2 mL fertilizer)"},
                    {"label": "C", "text": "Tank C (5 mL fertilizer)"},
                    {"label": "D", "text": "Tank D (10 mL fertilizer)"},
                ],
                "correct_answer": "A",
                "solution_steps": [
                    "A control group receives no experimental treatment so it can serve as a baseline.",
                    "Tank A received 0 mL of fertilizer while all other conditions stayed identical.",
                    "Therefore, Tank A (Choice A) is the control group.",
                ],
            },
            {
                "grade_level": 7,
                "topic": "Life Science",
                "difficulty": 2,
                "question_type": QuestionType.MULTIPLE_CHOICE,
                "prompt_latex": (
                    "What is the **independent variable** in this investigation?"
                ),
                "choices": [
                    {"label": "A", "text": "The water temperature (22°C)"},
                    {"label": "B", "text": "The volume of fertilizer added to each tank"},
                    {"label": "C", "text": "The dissolved oxygen concentration on Day 14"},
                    {"label": "D", "text": "The species of aquatic plant used"},
                ],
                "correct_answer": "B",
                "solution_steps": [
                    "The independent variable is the factor intentionally changed by the experimenter.",
                    "The students varied the amount of fertilizer (0, 2, 5, and 10 mL) across the four tanks.",
                    "Choice B correctly identifies the independent variable.",
                ],
            },
            {
                "grade_level": 7,
                "topic": "Earth Science",
                "difficulty": 3,
                "question_type": QuestionType.MULTIPLE_CHOICE,
                "prompt_latex": (
                    "Why did dissolved oxygen drop sharply in Tanks C and D by Day 14?"
                ),
                "choices": [
                    {"label": "A", "text": "Fertilizer directly evaporated all oxygen gas from the water."},
                    {"label": "B", "text": "Surface algal blooms blocked sunlight, reducing photosynthesis by submerged plants and increasing decomposition."},
                    {"label": "C", "text": "Daphnia consumed all the fertilizer before plants could grow."},
                    {"label": "D", "text": "The grow lights turned off after Day 7."},
                ],
                "correct_answer": "B",
                "solution_steps": [
                    "Notice in paragraph 2 that dense algal blooms covered the surface of Tanks C and D.",
                    "Blocked sunlight prevented submerged Elodea from photosynthesizing and releasing oxygen.",
                    "Choice B explains this ecological chain reaction.",
                ],
            },
            {
                "grade_level": 8,
                "topic": "Physical Science",
                "difficulty": 4,
                "question_type": QuestionType.NUMERIC_INPUT,
                "prompt_latex": (
                    "By how many $\\text{mg/L}$ did dissolved oxygen decrease in Tank D "
                    "between Day 1 ($8.4\\text{ mg/L}$) and Day 14 ($1.9\\text{ mg/L}$)?"
                ),
                "choices": None,
                "correct_answer": "6.5",
                "solution_steps": [
                    "Identify the Day 1 dissolved oxygen level: $8.4\\text{ mg/L}$.",
                    "Identify the Day 14 dissolved oxygen level in Tank D: $1.9\\text{ mg/L}$.",
                    "Subtract to find the decrease: $8.4 - 1.9 = 6.5\\text{ mg/L}$.",
                ],
            },
            {
                "grade_level": 8,
                "topic": "Earth Science",
                "difficulty": 5,
                "question_type": QuestionType.MULTIPLE_CHOICE,
                "prompt_latex": (
                    "Which real-world environmental policy would most directly prevent the "
                    "outcome observed in Tank D?"
                ),
                "choices": [
                    {"label": "A", "text": "Removing all submerged plants from local lakes"},
                    {"label": "B", "text": "Establishing vegetated buffer strips along farms to filter excess nitrogen and phosphorus"},
                    {"label": "C", "text": "Increasing water temperature in lakes during summer"},
                    {"label": "D", "text": "Adding more Daphnia to fertilizer factories"},
                ],
                "correct_answer": "B",
                "solution_steps": [
                    "The drop in oxygen was triggered by excess nitrogen-phosphorus fertilizer entering the water.",
                    "Vegetated buffer strips absorb runoff nutrients before they reach ponds or lakes.",
                    "Choice B directly addresses the root cause.",
                ],
            },
        ],
    },
    {
        "subject": Subject.SOCIAL_STUDIES,
        "passage": {
            "title": "Federalist No. 51 Excerpt: Checks and Balances",
            "grade_level": 8,
            "lexile_band": "1080L-1180L",
            "content": (
                "In February 1788, James Madison published Federalist No. 51 to explain how "
                "the proposed U.S. Constitution would prevent any single branch of government "
                "from accumulating tyrannical power. Madison wrote: \"Ambition must be made "
                "to counteract ambition. The interest of the man must be connected with the "
                "constitutional rights of the place.\"\n\n"
                "To achieve this balance, the Constitution divides federal authority among "
                "three separate branches—legislative (Congress), executive (President), and "
                "judicial (Supreme Court)—and grants each branch specific constitutional "
                "checks over the others, such as the presidential veto, congressional "
                "override, and judicial review."
            ),
        },
        "questions": [
            {
                "grade_level": 6,
                "topic": "Civics",
                "difficulty": 1,
                "question_type": QuestionType.MULTIPLE_CHOICE,
                "prompt_latex": (
                    "According to the passage, which three branches share federal authority "
                    "under the U.S. Constitution?"
                ),
                "choices": [
                    {"label": "A", "text": "Legislative, executive, and judicial"},
                    {"label": "B", "text": "Federal, state, and municipal"},
                    {"label": "C", "text": "Senate, cabinet, and governors"},
                    {"label": "D", "text": "Monarchy, parliament, and courts"},
                ],
                "correct_answer": "A",
                "solution_steps": [
                    "Check paragraph 2 of the passage for the three branches.",
                    "It lists legislative (Congress), executive (President), and judicial (Supreme Court).",
                    "Choice A matches directly.",
                ],
            },
            {
                "grade_level": 7,
                "topic": "History",
                "difficulty": 2,
                "question_type": QuestionType.NUMERIC_INPUT,
                "prompt_latex": (
                    "In what year was Federalist No. 51 published?"
                ),
                "choices": None,
                "correct_answer": "1788",
                "solution_steps": [
                    "Look at the opening sentence of the passage.",
                    "It states: 'In February 1788, James Madison published Federalist No. 51'.",
                    "The year is 1788.",
                ],
            },
            {
                "grade_level": 7,
                "topic": "Civics",
                "difficulty": 3,
                "question_type": QuestionType.MULTIPLE_CHOICE,
                "prompt_latex": (
                    "What does Madison mean by \"Ambition must be made to counteract ambition\"?"
                ),
                "choices": [
                    {"label": "A", "text": "Citizens should avoid running for public office."},
                    {"label": "B", "text": "Each branch's desire to protect its own power will naturally limit overreach by the other branches."},
                    {"label": "C", "text": "The President should have unlimited authority over Congress."},
                    {"label": "D", "text": "States should compete militarily against the federal government."},
                ],
                "correct_answer": "B",
                "solution_steps": [
                    "Consider the context in paragraph 1: Madison is explaining how to prevent tyrannical power.",
                    "By giving each branch its own constitutional tools, one branch's self-interest checks another's.",
                    "Choice B accurately summarizes this principle.",
                ],
            },
            {
                "grade_level": 8,
                "topic": "Geography",
                "difficulty": 4,
                "question_type": QuestionType.MULTIPLE_CHOICE,
                "prompt_latex": (
                    "During the 1787–1788 ratification debates, why did geographic size "
                    "matter to Federalists like Madison?"
                ),
                "choices": [
                    {"label": "A", "text": "A large republic makes it harder for a single local faction to dominate the entire nation."},
                    {"label": "B", "text": "Small republics were forbidden from trading across rivers."},
                    {"label": "C", "text": "Geographic size eliminated the need for a judicial branch."},
                    {"label": "D", "text": "Only coastal states were allowed to vote on ratification."},
                ],
                "correct_answer": "A",
                "solution_steps": [
                    "Recall Madison's argument in the Federalist Papers regarding an extended republic.",
                    "A larger geographic territory encompasses more diverse interests, preventing one faction from seizing total control.",
                    "Choice A captures this geographic-political reasoning.",
                ],
            },
            {
                "grade_level": 8,
                "topic": "Civics",
                "difficulty": 5,
                "question_type": QuestionType.MULTIPLE_CHOICE,
                "prompt_latex": (
                    "Which sequence best illustrates **checks and balances** in action?"
                ),
                "choices": [
                    {"label": "A", "text": "Congress passes a bill, the President vetoes it, and Congress overrides the veto with a two-thirds vote."},
                    {"label": "B", "text": "A governor appoints a mayor without a city council."},
                    {"label": "C", "text": "The Supreme Court writes and enforces a new tax law."},
                    {"label": "D", "text": "The President dissolves Congress during an election year."},
                ],
                "correct_answer": "A",
                "solution_steps": [
                    "Checks and balances require one branch to restrain or review another's action.",
                    "A presidential veto followed by a congressional two-thirds override involves both executive and legislative checks.",
                    "Choice A is the only constitutional example.",
                ],
            },
        ],
    },
]


async def seed_database(session: AsyncSession) -> SeedSummary:
    """Idempotently populate sample users, AMC Math questions, and ELA passages/questions."""
    users_created = 0
    passages_created = 0
    questions_created = 0

    # 1. Seed sample students (idempotent by unique email)
    for raw_user in SEED_USERS:
        validated_user = UserCreate.model_validate(raw_user)
        existing_user = await session.scalar(
            select(User).where(User.email == validated_user.email)
        )
        if existing_user is None:
            session.add(
                User(
                    email=validated_user.email,
                    full_name=validated_user.full_name,
                    grade_level=validated_user.grade_level,
                )
            )
            users_created += 1

    # 2. Seed AMC Math questions (idempotent by subject + prompt_latex)
    for raw_q in SEED_AMC_MATH_QUESTIONS:
        validated_q = QuestionCreate.model_validate(raw_q)
        existing_q = await session.scalar(
            select(Question).where(
                Question.subject == validated_q.subject,
                Question.prompt_latex == validated_q.prompt_latex,
            )
        )
        if existing_q is None:
            session.add(
                Question(
                    subject=validated_q.subject,
                    grade_level=validated_q.grade_level,
                    topic=validated_q.topic,
                    difficulty=validated_q.difficulty,
                    question_type=validated_q.question_type,
                    passage_id=None,
                    prompt_latex=validated_q.prompt_latex,
                    choices=(
                        [c.model_dump() for c in validated_q.choices]
                        if validated_q.choices is not None
                        else None
                    ),
                    correct_answer=validated_q.correct_answer,
                    solution_steps=validated_q.solution_steps,
                )
            )
            questions_created += 1

    # 3. Seed ELA passages and linked questions
    for bundle in SEED_ELA_PASSAGES_AND_QUESTIONS:
        validated_passage = PassageCreate.model_validate(bundle["passage"])
        passage = await session.scalar(
            select(Passage).where(Passage.title == validated_passage.title)
        )
        if passage is None:
            passage = Passage(
                title=validated_passage.title,
                content=validated_passage.content,
                grade_level=validated_passage.grade_level,
                lexile_band=validated_passage.lexile_band,
            )
            session.add(passage)
            await session.flush()
            passages_created += 1

        for raw_q in bundle["questions"]:
            q_payload = {
                **raw_q,
                "subject": Subject.ELA,
                "grade_level": passage.grade_level,
                "passage_id": passage.id,
            }
            validated_q = QuestionCreate.model_validate(q_payload)
            existing_q = await session.scalar(
                select(Question).where(
                    Question.subject == validated_q.subject,
                    Question.passage_id == passage.id,
                    Question.prompt_latex == validated_q.prompt_latex,
                )
            )
            if existing_q is None:
                session.add(
                    Question(
                        subject=validated_q.subject,
                        grade_level=validated_q.grade_level,
                        topic=validated_q.topic,
                        difficulty=validated_q.difficulty,
                        question_type=validated_q.question_type,
                        passage_id=passage.id,
                        prompt_latex=validated_q.prompt_latex,
                        choices=(
                            [c.model_dump() for c in validated_q.choices]
                            if validated_q.choices is not None
                            else None
                        ),
                        correct_answer=validated_q.correct_answer,
                        solution_steps=validated_q.solution_steps,
                    )
                )
                questions_created += 1

    # 4. Seed Science & Social Studies passages and linked questions
    for bundle in SEED_EXTRA_SUBJECT_BUNDLES:
        validated_passage = PassageCreate.model_validate(bundle["passage"])
        passage = await session.scalar(
            select(Passage).where(Passage.title == validated_passage.title)
        )
        if passage is None:
            passage = Passage(
                title=validated_passage.title,
                content=validated_passage.content,
                grade_level=validated_passage.grade_level,
                lexile_band=validated_passage.lexile_band,
            )
            session.add(passage)
            await session.flush()
            passages_created += 1

        for raw_q in bundle["questions"]:
            q_payload = {
                **raw_q,
                "subject": bundle["subject"],
                "passage_id": passage.id,
            }
            validated_q = QuestionCreate.model_validate(q_payload)
            existing_q = await session.scalar(
                select(Question).where(
                    Question.subject == validated_q.subject,
                    Question.passage_id == passage.id,
                    Question.prompt_latex == validated_q.prompt_latex,
                )
            )
            if existing_q is None:
                session.add(
                    Question(
                        subject=validated_q.subject,
                        grade_level=validated_q.grade_level,
                        topic=validated_q.topic,
                        difficulty=validated_q.difficulty,
                        question_type=validated_q.question_type,
                        passage_id=passage.id,
                        prompt_latex=validated_q.prompt_latex,
                        choices=(
                            [c.model_dump() for c in validated_q.choices]
                            if validated_q.choices is not None
                            else None
                        ),
                        correct_answer=validated_q.correct_answer,
                        solution_steps=validated_q.solution_steps,
                    )
                )
                questions_created += 1

    await session.commit()

    total_users = len((await session.scalars(select(User))).all())
    total_passages = len((await session.scalars(select(Passage))).all())
    total_questions = len((await session.scalars(select(Question))).all())

    return SeedSummary(
        users_created=users_created,
        passages_created=passages_created,
        questions_created=questions_created,
        total_users=total_users,
        total_passages=total_passages,
        total_questions=total_questions,
    )


async def main() -> None:
    """CLI entry point for running the question bank seeder."""
    try:
        async with AsyncSessionLocal() as session:
            summary = await seed_database(session)
        print(
            "Seed completed: "
            f"created(users={summary.users_created}, "
            f"passages={summary.passages_created}, "
            f"questions={summary.questions_created}) | "
            f"totals(users={summary.total_users}, "
            f"passages={summary.total_passages}, "
            f"questions={summary.total_questions})"
        )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
