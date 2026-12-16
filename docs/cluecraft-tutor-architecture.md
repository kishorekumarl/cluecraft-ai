# ClueCraft AI – Grade-Aware Socratic Tutor
## System Architecture & Technical Design

**Technology Stack:** Python | LangGraph | LangChain | LLM | ToolNode  
**Architecture Pattern:** Stateful Graph Workflow  
**Primary Objective:** Adaptive Socratic Learning for Grades 6–8

---

## 1. Architecture Overview

The workflow follows a sequential graph-based architecture with a conditional tool-execution loop.

At a high level:

1. Load the student's context.
2. Calculate the appropriate hint level.
3. Generate a grade-aware system prompt.
4. Invoke the LLM tutor.
5. Determine whether a tool needs to be executed.
6. If a tool is called, execute it and return the result to the tutor.
7. Otherwise, return the tutor's response.

The workflow maintains state throughout the execution using LangGraph's `TutorState`.

## 2. Architecture Diagram

### 2.1 High-Level LangGraph Workflow

```mermaid
flowchart TD
    A([START]) --> B[load_context_and_hint_tier]
    B --> C[build_grade_prompt]
    C --> D[tutor_agent_node]

    D --> E{tools_condition}

    E -->|Tool Call Required| F[ToolNode]
    E -->|No Tool Call| G([END])

    F -->|Tool Result| D

    style A fill:#d1fae5,stroke:#059669,color:#065f46
    style G fill:#d1fae5,stroke:#059669,color:#065f46
    style D fill:#dbeafe,stroke:#2563eb,color:#1e40af
    style F fill:#fef3c7,stroke:#d97706,color:#92400e
    style E fill:#f3e8ff,stroke:#9333ea,color:#581c87
```

**Explanation of each node:**

| Node | Responsibility |
|---|---|
| START | Entry point of the LangGraph workflow. |
| load_context_and_hint_tier | Reads previous assistant interaction count and determines hint level. |
| build_grade_prompt | Generates a system prompt using grade, subject, topic, and hint level. |
| tutor_agent_node | Invokes the LLM and generates a Socratic response. |
| tools_condition | Checks whether the LLM response contains tool calls. |
| tools | Executes the requested deterministic verification tool. |
| END | Completes the workflow and returns the response. |

### 2.2 Internal Tutor Agent Architecture

The tutor agent has multiple inputs that influence the generated response.

```mermaid
flowchart TB
    A[Student Input] --> B[TutorState]

    B --> C[Grade Level]
    B --> D[Subject and Topic]
    B --> E[Conversation History]
    B --> F[Student Draft Answer]
    B --> G[Question and Passage]

    C --> H[Prompt Builder]
    D --> H
    E --> H
    F --> H
    G --> H

    H --> I[Grade-Aware System Prompt]
    I --> J[LLM Provider]

    J --> K{Tool Required?}

    K -->|Yes| L[Math Verification Tool]
    L --> M[Tool Result]
    M --> J

    K -->|No| N[Socratic Response]

    style H fill:#dbeafe,stroke:#2563eb,color:#1e40af
    style J fill:#f3e8ff,stroke:#9333ea,color:#581c87
    style L fill:#fef3c7,stroke:#d97706,color:#92400e
    style N fill:#d1fae5,stroke:#059669,color:#065f46
```

---

## 3. TutorState – Shared State Management

`TutorState` is the central state object shared across all LangGraph nodes.

It maintains student context, learning progress, conversation history, and tutoring instructions.

### State Structure

| Field | Type | Purpose |
|---|---|---|
| messages | List[AnyMessage] | Stores conversation history. |
| grade_level | int | Student's grade (6, 7, or 8). |
| subject | str | AMC_MATH, ELA, SCIENCE, etc. |
| topic | str | Current learning topic. |
| question_prompt | str | Original question presented to the student. |
| passage_content | Optional[str] | Reading passage for ELA. |
| solution_steps | List[str] | Reference solution steps. |
| correct_answer | str | Expected correct answer. |
| prior_assistant_count | int | Previous assistant interaction count. |
| hint_level | int | Current hint tier (1–3). |
| student_draft | Optional[str] | Student's current answer or working. |
| system_prompt | str | Dynamically generated tutoring instructions. |

### Important Implementation Detail

```python
messages: Annotated[list[AnyMessage], add_messages]
```

`add_messages` is a LangGraph message reducer.

Instead of replacing the existing message history, it appends new messages to the existing conversation state (subject to message ID update semantics).

This allows the tutor to maintain conversational context across multiple interactions.

---

## 4. Progressive Hint Engine

The system uses three hint levels to gradually increase assistance without immediately revealing the answer.

### Hint Calculation

Implemented in:

```python
def load_context_and_hint_tier(state: TutorState):
    prior_count = state.get("prior_assistant_count", 0)

    return {
        "hint_level": min(3, max(0, prior_count) + 1)
    }
```

### Hint Progression

| Prior Assistant Count | Hint Level | Behavior |
|---:|---:|---|
| 0 | 1 | Conceptual Nudge |
| 1 | 2 | Guided First Step |
| 2 or more | 3 | Parallel Worked Example |

### Hint Level 1 – Conceptual Nudge

The tutor identifies the underlying concept or relevant formula.

Example:

Student: How do I solve this percentage problem?

Tutor: Think about what percentage means. Can you identify the total value and the part you are trying to find?

The tutor does not provide calculations or solution steps.

### Hint Level 2 – Guided First Step

The tutor introduces the first solution step and asks the student to perform it.

Example:

Tutor: Let's start by identifying the total value. What number should we use as the base for calculating the percentage?

### Hint Level 3 – Parallel Worked Example

The tutor explains a similar problem using different numbers.

Example:

Tutor: Let's consider a similar example. If 20% of a number is 10, how would you find the original number? Let's work through that example together.

The tutor stops short of revealing the actual question's answer.

---

## 5. Grade-Aware Prompt Engineering

The `build_grade_prompt()` node calls `build_system_prompt()` to generate dynamic instructions.

The generated prompt considers:

- Grade level
- Subject
- Topic
- Question
- Reading passage
- Student's draft answer
- Hint level
- Solution steps
- Correct answer

### Grade Calibration

| Grade | Teaching Style | Expected Complexity |
|---|---|---|
| Grade 6 | Warm, encouraging, simple explanations | Everyday analogies and short sentences |
| Grade 7 | Structured reasoning | Pre-algebra and literary terminology |
| Grade 8 | Concise and analytical | AMC math terminology and textual evidence |

### Subject-Specific Personas

The architecture supports specialized teaching instructions.

**Science:**
- Scientific method.
- Independent and dependent variables.
- Control variables.
- Data interpretation.

**Social Studies:**
- Historical context.
- Cause-and-effect reasoning.
- Civics and geography.
- Evidence from primary sources.

**Math:**
- Mathematical reasoning.
- Step-by-step guidance.
- Deterministic intermediate calculations.

**ELA:**
- Reading comprehension.
- Literary devices.
- Textual evidence.
- Guided elimination strategies.

---

## 6. LLM Provider Architecture

The `get_tutor_llm()` function provides a flexible LLM abstraction.

The application selects a model based on environment configuration.

```mermaid
flowchart TD
    A[get_tutor_llm] --> B{Provider Configured?}

    B -->|Anthropic| C[ChatAnthropic]
    B -->|Google GenAI| D[ChatGoogleGenerativeAI]
    B -->|Default / OpenAI| E[ChatOpenAI]

    C --> F[BaseChatModel]
    D --> F
    E --> F

    F --> G[Tutor Agent]

    style F fill:#dbeafe,stroke:#2563eb,color:#1e40af
```

### Configuration

| Environment Variable | Purpose |
|---|---|
| TUTOR_LLM_PROVIDER | Selects the LLM provider. |
| TUTOR_MODEL | Specifies the model name. |
| ANTHROPIC_API_KEY | Anthropic authentication. |
| GOOGLE_API_KEY | Google authentication. |

Default model configurations:

- Anthropic: Claude Haiku 4.5
- Google: Gemini 2.0 Flash
- OpenAI: GPT-4o

Temperature is configured to `0.3` for relatively consistent tutoring responses.

The use of `BaseChatModel` allows the graph to remain largely independent of the underlying model provider.

---

## 7. Tool Execution Architecture

The system integrates a deterministic verification tool:

```python
verify_student_math_step
```

The tool is registered with LangGraph's `ToolNode`.

### Tool Execution Flow

1. Student submits a mathematical expression or intermediate calculation.
2. The tutor identifies that deterministic verification is needed.
3. The LLM generates a tool call.
4. `tools_condition` detects the tool call.
5. `ToolNode` executes `verify_student_math_step`.
6. The result is added to the conversation.
7. The tutor agent receives the tool result.
8. The LLM generates a student-friendly explanation.

### Example

```mermaid
sequenceDiagram
    participant S as Student
    participant T as Tutor Agent
    participant R as Tool Router
    participant V as Math Verification Tool

    S->>T: My calculation is 25 / 5 = 6
    T->>R: Request verification
    R->>V: Execute verify_student_math_step
    V-->>R: Result: Incorrect, expected 5
    R-->>T: Return verification result
    T->>T: Interpret tool result
    T-->>S: Let's check the division again.
```

**Why use deterministic tools?**

LLMs can make mistakes in arithmetic and algebraic simplification.

Using a verification tool reduces dependency on the LLM's internal mathematical reasoning and provides a more reliable way to check intermediate student work.

---

## 8. End-to-End Execution Lifecycle

The following sequence represents one complete tutoring interaction.

```mermaid
sequenceDiagram
    participant UI as Student UI
    participant API as Backend API
    participant LG as LangGraph
    participant ST as TutorState
    participant PB as Prompt Builder
    participant LLM as LLM
    participant TOOL as Verification Tool

    UI->>API: Submit question and student response
    API->>ST: Initialize / restore state
    API->>LG: Invoke graph

    LG->>ST: Read student context
    LG->>LG: Calculate hint level
    LG->>PB: Build grade-aware prompt
    PB-->>LG: Return system prompt

    LG->>LLM: Invoke tutor with conversation history

    alt Math verification required
        LLM->>TOOL: Call verification tool
        TOOL-->>LLM: Return verification result
        LLM-->>LG: Generate Socratic response
    else No tool required
        LLM-->>LG: Generate Socratic response
    end

    LG-->>API: Return updated state and response
    API-->>UI: Display tutor response
```

---

## 9. LangGraph Implementation Mapping

The following code defines the graph's execution sequence:

```python
graph = StateGraph(TutorState)

graph.add_node(
    "load_context_and_hint_tier",
    load_context_and_hint_tier
)

graph.add_node(
    "build_grade_prompt",
    build_grade_prompt
)

graph.add_node(
    "tutor_agent_node",
    tutor_agent_node
)

graph.add_node(
    "tools",
    ToolNode([verify_student_math_step])
)

graph.add_edge(
    START,
    "load_context_and_hint_tier"
)

graph.add_edge(
    "load_context_and_hint_tier",
    "build_grade_prompt"
)

graph.add_edge(
    "build_grade_prompt",
    "tutor_agent_node"
)

graph.add_conditional_edges(
    "tutor_agent_node",
    tools_condition
)

graph.add_edge(
    "tools",
    "tutor_agent_node"
)

return graph.compile()
```

The graph uses:

- `StateGraph` for stateful orchestration.
- `START` for workflow initialization.
- `END` as the default destination when `tools_condition` detects no tool calls.
- `add_conditional_edges()` for dynamic routing.
- `ToolNode` for tool execution.
- `compile()` to create an executable graph.

---

## 10. Important Design Considerations and Improvements

The current implementation provides a good foundation. The following improvements would make it more production-ready.

| Area | Current Implementation | Recommended Improvement |
|---|---|---|
| State persistence | State is passed through graph execution. | Add a LangGraph checkpointer for persistent conversations. |
| Student progress | Uses prior assistant count. | Track actual learning progress and hint usage. |
| Answer protection | System prompt instructs LLM not to reveal answers. | Add server-side output validation and answer-leak detection. |
| Tool execution | Math verification tool. | Add input validation, error handling and tool execution limits. |
| Model reliability | Temperature 0.3. | Add evaluation datasets and regression testing. |
| Observability | No explicit tracing in this graph. | Integrate LangSmith tracing and evaluation. |
| Error handling | No explicit recovery node. | Add retry and graceful failure handling. |
| Grade calibration | Static grade-specific instructions. | Evaluate prompts against grade-specific benchmarks. |

### Important: Answer Protection

One important security consideration is that `correct_answer` is currently included in the LLM system prompt.

A system prompt is not a guaranteed security boundary. A student may attempt prompt injection or repeatedly request the answer.

For stronger protection:

1. Keep the authoritative answer in backend-controlled state.
2. Avoid exposing it to the LLM unless absolutely necessary.
3. Validate generated responses against answer-leak rules.
4. Add a retry or safe-response fallback when a response violates the policy.

### Important: Hint Progression

The current implementation derives the hint level from `prior_assistant_count`.

This means every assistant interaction potentially advances the hint level, even when the student has not explicitly requested a hint.

A better long-term design would track:

- Number of hints requested.
- Number of incorrect attempts.
- Student understanding.
- Whether the student is stuck.
- Whether the student successfully completed the current step.

This would make hint progression more pedagogically meaningful.

---

## 11. Testing Strategy

As this is an AI-powered tutoring workflow, testing should cover both deterministic behavior and non-deterministic LLM responses.

| Test Category | What to Validate |
|---|---|
| Unit Testing | Hint calculation and prompt generation. |
| State Testing | Message history and state updates. |
| Routing Testing | Correct tool invocation and END routing. |
| Tool Testing | Mathematical verification correctness. |
| Prompt Testing | Grade-specific language and hint instructions. |
| Guardrail Testing | No direct answer leakage. |
| Integration Testing | Complete LangGraph execution. |
| LLM Evaluation | Response relevance, correctness and teaching quality. |
| Regression Testing | Previously validated questions continue to work. |

### Example Test Scenarios

1. Grade 6 student receives simple explanations.
2. Grade 8 student receives appropriate mathematical terminology.
3. First interaction generates Hint Tier 1.
4. Second interaction generates Hint Tier 2.
5. Third interaction generates Hint Tier 3.
6. Incorrect mathematical expressions are verified by the tool.
7. Correct intermediate expressions are accepted.
8. ELA questions do not unnecessarily invoke the math tool.
9. Student prompt injection does not reveal the answer.
10. Tool execution errors do not crash the entire tutoring workflow.

---

## 12. Key Architectural Benefits

**1. Stateful orchestration**

LangGraph manages the flow of information and conversation state across multiple nodes.

**2. Separation of responsibilities**

Context loading, prompt generation, LLM invocation, and tool execution are separated into independent components.

**3. Adaptive learning**

Students receive different explanations depending on their grade and current hint level.

**4. Deterministic verification**

Mathematical calculations can be checked using Python-based tools rather than relying exclusively on LLM output.

**5. Provider independence**

The application can switch between OpenAI, Anthropic, and Google models without rewriting the overall graph.

**6. Extensibility**

Additional subject-specific agents, evaluation nodes, moderation nodes, and learning analytics can be integrated into the existing workflow.

---

## 13. Future Architecture Roadmap

The current architecture is a single-agent tutoring workflow with tool integration. It can evolve into a multi-agent learning platform.

Potential future components:

```mermaid
flowchart TD
    A[Student Request] --> B[Supervisor / Learning Orchestrator]

    B --> C[Math Tutor Agent]
    B --> D[ELA Tutor Agent]
    B --> E[Science Tutor Agent]
    B --> F[Social Studies Tutor Agent]

    C --> G[Learning Evaluation Agent]
    D --> G
    E --> G
    F --> G

    G --> H[Student Progress Agent]
    H --> I[Learning Analytics and Memory]
    H --> J[Student UI]

    style B fill:#dbeafe,stroke:#2563eb,color:#1e40af
    style G fill:#f3e8ff,stroke:#9333ea,color:#581c87
    style H fill:#d1fae5,stroke:#059669,color:#065f46
```

This is a proposed future architecture, not the current implementation.

---

## 14. Final Summary

ClueCraft AI uses LangGraph as its orchestration layer and LangChain as its LLM integration layer.

The workflow follows a controlled sequence:

**Student Context → Hint Calculation → Grade-Aware Prompt → LLM Tutor → Conditional Tool Execution → Socratic Response**

The central architectural principle is to make learning interactive rather than simply providing answers.

By combining stateful orchestration, adaptive prompting, deterministic verification, and answer-protection mechanisms, the platform creates a foundation for a personalized AI learning experience for middle-school students.

**Architecture classification:** Stateful, conditional, tool-enabled, single-agent LangGraph workflow.