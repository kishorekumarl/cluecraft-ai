# ClueCraft AI

[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://python.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![LangGraph](https://img.shields.io/badge/built%20with-LangGraph-orange)](https://www.langgraph.com)
[![React / Next.js](https://img.shields.io/badge/React-Next.js-blue.svg)](https://nextjs.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-green.svg)](https://fastapi.tiangolo.com)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Database-blue.svg)](https://www.postgresql.org)
[![SymPy](https://img.shields.io/badge/SymPy-Math%20Verification-purple.svg)](https://www.sympy.org)


**Live Portal:** [cluecraft-ai.vercel.app](https://vercel.app) | **API Health:** [cluecraftai-production.up.railway.app/api/health](https://cluecraftai-production.up.railway.app/api/health)


## What This Is

ClueCraft AI is an open-source, adaptive middle school (Grades 6–8) learning and assessment portal built for AMC 8 Math, English Language Arts (ELA), Science, and Social Studies. 
It pairs a deterministic test engine with a grade-calibrated LangGraph Socratic tutor that delivers progressive, 3-tier hints (Conceptual Nudge → Guided First Step → Parallel Worked Example) without revealing answers—backed by SymPy symbolic math verification so intermediate student calculations are checked accurately rather than relying on LLM mental math.

## Problem Statement

Middle school students (Grades 6–8) preparing for standardized assessments and competitions like the AMC 8 face two major challenges when practicing independently online:

- Static, One-Size-Fits-All Question Banks: Traditional test portals serve fixed question sets that fail to adapt to a student's current mastery level—either overwhelming beginners with competition-level problems or boring advanced learners with repetitive basics.
- Answer-Leaking AI Tools: General-purpose AI chatbots often solve math equations or summarize reading passages outright when asked for help, undermining genuine conceptual learning and critical thinking. Additionally, LLMs frequently make mental-math errors on multi-step algebra and combinatorics problems.
- ClueCraft AI solves this by pairing an adaptive multi-subject assessment engine (AMC 8 Math, ELA, Science, and Social Studies) with a grade-calibrated LangGraph Socratic tutor backed by SymPy deterministic math verification—guiding students through progressive, 3-tier clues without ever giving away the final answer.

## Why it is hard

Building an AI-powered assessment and tutoring platform for middle schoolers presents four core technical challenges that generic LLM wrappers fail to solve:

- Preventing Answer Leakage While Staying Helpful: Standard LLMs naturally default to solving problems completely. Designing a tutor that guides a student through multi-step reasoning—escalating from a subtle conceptual nudge to a worked parallel example without revealing the final answer—requires stateful prompt orchestration rather than a single static system prompt.
- Eliminating LLM Mental-Math Hallucinations: Language models routinely make arithmetic and algebraic errors on competition-level AMC 8 problems (such as combinatorics, modular arithmetic, and geometry). Reliable math tutoring requires pairing the LLM with a deterministic symbolic math engine (SymPy) to verify both generated problems and intermediate student steps.
- Calibrating Pedagogy Across Grades 6–8: A 6th grader learning pre-algebra ratios needs concrete, everyday analogies, whereas an 8th grader preparing for competition math needs formal algebraic notation. Dynamically adapting vocabulary, tone, and difficulty (1–5) in real time demands tight coordination between user session state and the AI agent.
- Multi-Subject Context & Timed Exam Integrity: Supporting shared reading passages (for ELA, Science lab scenarios, and Social Studies primary sources), strict assessment lockouts during live AMC 8 Mock Exams, and seamless post-exam Socratic review requires cleanly separating deterministic test state from conversational AI state.

## Features

- Adaptive Multi-Subject Assessment (AMC_MATH, ELA, SCIENCE, SOCIAL_STUDIES): Dynamically adjusts question difficulty (1–5) based on accuracy and hint usage across competition math and passage-based subjects.
- Grade-Calibrated Socratic AI Tutor (LangGraph + SymPy): Delivers progressive 3-tier clues (Conceptual Nudge → Guided First Step → Parallel Worked Example) tailored to Grades 6–8 without revealing answers, using SymPy to deterministically verify intermediate math steps.
- Timed AMC 8 Mock Exam Mode: Simulates the official 25-question, 40-minute AMC 8 exam with live countdown sync, question flagging, auto-save, +1 / 0 scoring, and post-exam AI review.
- Student Auth & Progress Dashboard: Supports JWT registration/login alongside instant Grade 6–8 demo profiles and multi-subject accuracy and peak difficulty tracking.
- SymPy-Verified Question Pipeline: Includes CLI and API tools (generate_questions.py and import_questions.py) to generate, symbolically validate, and bulk-import JSON question packs.

## Quick Start with Docker Compose

1. Copy the root environment template and add at least one LLM API key (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, or `GOOGLE_API_KEY`):

   ```bash
   cp .env.example .env
   ```

2. Build and start PostgreSQL, FastAPI (auto-runs Alembic migrations and seeds initial questions), and Next.js:

   ```bash
   docker compose up --build -d
   ```

   - Frontend: [http://localhost:3000](http://localhost:3000)
   - Backend API docs: [http://localhost:8000/docs](http://localhost:8000/docs)

3. Import additional question packs inside the running backend container:

   ```bash
   docker compose exec backend python3 scripts/import_questions.py --file data/generated/amc_g7_comb.json
   ```

4. Tear down cleanly:

   ```bash
   docker compose down
   # Or also remove the PostgreSQL volume to reset the database:
   docker compose down -v
   ```

## Architecture

- **Backend (`backend/`)**: FastAPI, async SQLAlchemy 2.0, PostgreSQL, Alembic, SymPy deterministic math equivalence & step verification, and a LangGraph Grade-Aware Socratic Tutor.
- **Frontend (`frontend/`)**: Next.js (App Router), TypeScript, Tailwind CSS, and `katex` / `react-katex` for inline and block LaTeX rendering.

### System Architecture Diagram

flowchart TD
 subgraph Client ["Frontend (Vercel — React / Next.js 14+)"]
        UI["Split-Screen Test Portal & Mock Exam UI"]
        KaTeX["KaTeX Math & Passage Renderer"]
        Drawer["Collapsible ClueCraft AI Drawer"]
    end

   subgraph Server ["Backend (Railway Docker — FastAPI + Python 3.11+)"]
        Auth["Student Auth & Progress API (/api/auth, /api/users)"]
        TestEngine["Test & Mock Exam Engine (/api/tests, /api/mock-exam)"]
        Grader["Subject Registry Grader (Math, ELA, Science, Social Studies)"]
        Puller["Adaptive Difficulty Question Puller"]
        TutorAPI["Tutor API (/api/tutor)"]
        Graph["LangGraph Socratic Tutor StateGraph"]
        SymPy["SymPy Symbolic Equivalence & Step Verifier"]
        Pipeline["Question Generator & Bulk Importer CLI/API"]
    end

   subgraph Data ["Database & External AI"]
        DB[("Neon PostgreSQL 16 (Async SQLAlchemy 2.0)")]
        LLM["LLM Provider Factory (OpenAI / Anthropic / Gemini)"]
    end

   UI --> Auth
   UI --> TestEngine
   Drawer --> TutorAPI

   Auth --> DB
   TestEngine --> Grader
   TestEngine --> Puller
   Grader --> SymPy
   Grader --> DB
   Puller --> DB

   TutorAPI -->|"Practice / Post-Exam Only"| Graph
   Graph --> LLM
   Graph <-->|"Tool Call"| SymPy
   TutorAPI --> DB

   Pipeline -->|"SymPy Verification"| SymPy
   Pipeline --> DB

### How a turn flows

sequenceDiagram
    actor Student
    participant UI as Next.js Portal (Vercel)
    participant API as FastAPI Test Engine (Railway)
    participant Tutor as LangGraph Socratic Agent
    participant SymPy as SymPy Math Tool
    participant DB as Neon PostgreSQL

   Student->>UI: 1. Start session (Grade 6–8, Subject, Mode)
    UI->>API: POST /api/tests/sessions
    API->>DB: Create TestSession & pull calibrated question
    API-->>UI: QuestionResponse (correct_answer stripped)

   opt Student requests a clue (Practice Mode only)
        Student->>UI: 2. Ask for hint or submit intermediate step
        UI->>API: POST /api/tutor/chat
        API->>Tutor: Load question, grade level & hint tier (1–3)
        opt AMC Math step verification
            Tutor->>SymPy: verify_student_math_step(expr)
            SymPy-->>Tutor: VALID_STEP / INVALID_STEP
        end
        Tutor-->>API: Socratic clue (answer guardrail enforced)
        API->>DB: Persist TutorMessage & increment hint count
        API-->>UI: TutorChatResponse (Markdown + KaTeX)
    end

   Student->>UI: 3. Submit final answer
    UI->>API: POST /api/tests/submit
    API->>SymPy: Grade symbolic / exact equivalence
    API->>DB: Save QuestionAttempt & scale difficulty (+1 / flat / -1)
    API-->>UI: Feedback + next calibrated question (or Summary)

### End-to-End Request Workflow

1. **Session Launch (`POST /api/tests/sessions`)**:
   - The student selects their Grade (6–8), Subject (`AMC_MATH` or `ELA`), and Mode (`PRACTICE` or `ASSESSMENT`) on the landing page.
   - `TestEngine` creates a `TestSession` and calls `pull_next_question()` (starting at difficulty `2` for Grade 6, `3` for Grades 7–8), returning a `QuestionResponse` **without** `correct_answer` or `solution_steps`.
2. **Socratic AI Clue Drawer (`POST /api/tutor/chat`)**:
   - Available only in `PRACTICE` mode (`ASSESSMENT` returns HTTP `403`).
   - `load_context_and_hint_tier` counts prior `ASSISTANT` messages in `TutorMessage` to set `hint_level` (`1: Nudge` -> `2: First Step` -> `3: Worked Example`, capped at `3`).
   - `build_grade_prompt` tailors tone for Grade 6, 7, or 8 and enforces a hard guardrail against revealing `correct_answer`.
   - For `AMC_MATH`, `tutor_agent_node` can invoke `verify_student_math_step` (SymPy) to deterministically validate intermediate algebraic steps.
3. **Answer Submission & Adaptation (`POST /api/tests/submit`)**:
   - `get_grader(subject)` grades multiple-choice or symbolic/numeric math expressions (`0.75` == `3/4`, `3*sqrt(2)` == `sqrt(18)`).
   - `pull_next_question()` adjusts difficulty (`+1` if unassisted correct, flat if hints were used, `-1` if incorrect), excludes already-answered questions, and prioritizes finishing the current ELA passage.
   - After 10 questions, the session is marked `COMPLETED` and the student is routed to `/session/[sessionId]/summary` (`GET /api/tests/sessions/{session_id}/summary`).

## Prerequisites

- Python 3.11+
- PostgreSQL 15+
- Node.js 20+ & npm

## 1. PostgreSQL & Backend Setup

Create the databases (`cluecraft` and `cluecraft_test`) and configure `DATABASE_URL`:

```bash
psql -d postgres -c "CREATE DATABASE cluecraft;"
psql -d postgres -c "CREATE DATABASE cluecraft_test;"
```

Run Alembic migrations and seed the question bank (3 demo students, 15 AMC Math questions, and 2 ELA passages with 10 questions):

```bash
cd backend
export DATABASE_URL="postgresql+asyncpg://$USER@localhost:5432/cluecraft"
alembic upgrade head
python3 scripts/seed_questions.py
```

Start the FastAPI server:

```bash
cd backend
export DATABASE_URL="postgresql+asyncpg://$USER@localhost:5432/cluecraft"
# Set your LLM provider key for live Socratic tutoring (e.g., OPENAI_API_KEY, ANTHROPIC_API_KEY, or GOOGLE_API_KEY)
uvicorn app.main:app --reload --port 8000
```

## 2. Backend Tests (`pytest`)

```bash
cd backend
export TEST_DATABASE_URL="postgresql+asyncpg://$USER@localhost:5432/cluecraft_test"
python3 -m pytest -v
```

## 3. Frontend Setup (`Next.js`)

```bash
cd frontend
npm install
cp .env.local.example .env.local
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser.
