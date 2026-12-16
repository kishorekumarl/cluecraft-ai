# ClueCraft AI

Adaptive middle school (Grades 6–8) assessment and Socratic AI tutoring portal for **AMC 8 Math** (`AMC_MATH`), **English Language Arts** (`ELA`), **Science** (`SCIENCE`), and **Social Studies** (`SOCIAL_STUDIES`).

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

```mermaid
flowchart TD
    Student["Student Browser (Next.js App Router)"]
    TestEngine["Test Engine (/api/tests)"]
    TutorAPI["Tutor API (/api/tutor)"]
    Grader["Subject Registry Grader (AMCMathGrader / ELAGrader)"]
    Puller["Adaptive Question Puller"]
    Graph["LangGraph Socratic Tutor Workflow"]
    SymPyTool["verify_student_math_step (SymPy Tool)"]
    LLM["LLM Provider (OpenAI / Anthropic / Gemini)"]
    DB[("PostgreSQL (Async SQLAlchemy 2.0)")]

    Student -->|"Start / Submit / Summary"| TestEngine
    Student -->|"Clue Chat / History"| TutorAPI
    TestEngine --> Grader
    TestEngine --> Puller
    Grader -->|"Symbolic Equivalence (SymPy)"| DB
    Puller -->|"Difficulty +1 / Flat / -1"| DB
    TutorAPI -->|"PRACTICE mode only (403 if ASSESSMENT)"| Graph
    Graph --> LLM
    Graph <-->|"Tool Call"| SymPyTool
    TutorAPI -->|"Persist TutorMessage"| DB
```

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
