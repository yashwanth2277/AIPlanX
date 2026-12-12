# AIPlanX

AIPlanX is an AI-powered project planning and management platform designed to automate work breakdown, plan validation, risk analysis, deterministic multi-week scheduling, progress tracking, monitoring alerts, milestones, and interactive dashboard analytics. Built with FastAPI, LangGraph, Groq LLMs, and React 19, AIPlanX bridges high-level generative AI planning with deterministic, constraint-based operational execution.

---

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [Dashboard Analytics](#dashboard-analytics)
- [Theme & Visual Design](#theme--visual-design)
- [System Architecture](#system-architecture)
- [How AIPlanX Works](#how-aiplanx-works)
- [Scheduling and Assignment Logic](#scheduling-and-assignment-logic)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
  - [Prerequisites](#prerequisites)
  - [Backend Setup](#backend-setup)
  - [Frontend Setup](#frontend-setup)
- [Configuration](#configuration)
- [Usage Guide](#usage-guide)
- [Planned Enhancements](#planned-enhancements)
- [License](#license)

---

## Overview

Traditional project management tools either require manual entry of work breakdowns and schedules or provide disconnected AI chatbots that lack operational awareness. AIPlanX solves this by offering an end-to-end workflow:

1. **Strategic AI Planning & Validation:** Generates multi-phase work breakdown structures, dependency graphs, risk matrices, and schedule estimates using LangGraph multi-agent pipelines powered by Groq LLMs, then validates structural, effort, skill, and dependency integrity (`utils/plan_validator.py`) before workspace initialization.
2. **Deterministic Operational Execution:** Converts validated plans into constraint-governed workspaces where `WorkScheduler` enforces weekly employee capacity limits, dependency ordering, skill matching, weighted progress tracking, monitoring alerts, and milestone synchronization through deterministic rules.
3. **Interactive Workspace & Analytics:** Presents seven interactive Royal Spectrum visualizations covering weighted completion, planned-vs-actual variance, composite schedule health, task status, team workload, live risk distribution, and completion velocity.
4. **Context-Aware Assistance:** A project copilot with context compaction and markdown chat rendering to provide immediate advisory insights within strict API token and rate limits.

---

## Key Features

### 1. AI-Powered Project Planning
- **Multi-Agent Pipeline:** Coordinates sequential agent stages using LangGraph: requirement analysis, task decomposition, risk analysis, schedule estimation, resource allocation, progress tracking, recommendation generation, and executive reporting.
- **Structured Plan Validation:** Enforces Pydantic schemas plus deterministic pre-workspace checks (unique task IDs, non-negative finite effort, priority validation, unknown/self/circular dependency detection, and skill structure validation).
- **Asynchronous Execution:** Long-running planning tasks run in background threads with real-time status polling (`/api/planning-jobs/{job_id}`).

### 2. Management Workspace
- **Overview Dashboard:** Summary KPIs, monitoring banner, seven interactive analytics graphs, key tasks table, recent activity feed, and milestone summary.
- **Tasks & Assignments:** Operational task management supporting execution status transitions (`Pending`, `In Progress`, `Blocked`, `Completed`), completion percentage (`0–100%`), actual hours spent, blocker notes, delay logging, collaborators, and capacity-aware reassignment.
- **Progress & Timeline:** Hour-weighted planned-vs-actual comparison chart paired with scheduled task week ranges and weekly team hour allocations.
- **Milestones & Deliverables:** Checkpoint management linked to operational tasks and deliverable acceptance workflows persisted alongside the workspace session.
- **Monitoring, Alerts & Reports:** Deterministic early-warning checks (`utils/monitoring_engine.py`) with `active`, `acknowledged`, and `resolved` alert lifecycle, plus full planning/management reports (`Reports & Analysis`) and session `Activity History`.

### 3. Team Management
- **Dual-Roster Support:**
  - *Global Planning Roster:* Standardized catalog of full-time employees and interns loaded from persistent data storage (`employees.csv` or database).
  - *Project-Scoped Team Members:* Project-specific roster allowing teams to define customized project personnel (`TM{id}`), roles, billable rates, capacity, and custom skill sets.
- **Workload & Allocation Tracking:** Dynamic monitoring of weekly allocated hours, billable costs, and capacity thresholds.

### 4. Task Assignment, Reassignment & Collaboration
- **Deterministic Skill Matching:** Automatic qualification evaluation comparing task skill prerequisites against candidate employee profiles.
- **Candidate Recommendation Engine:** Multi-factor scoring formula that weights skill match, availability, and seniority.
- **Seamless Reassignment:** Transfer task ownership between members while maintaining assignment integrity and updating workload metrics.
- **Multiple Collaborators:** Assign a primary owner and attach additional collaborators to complex tasks without overwriting existing ownership.
- **Project Member Dialog Integration:** Assign existing project tasks directly during the creation of new team members.

### 5. AI Project Assistant
- **Context-Aware Assistance:** Real-time chat copilot capable of answering questions about tasks, blockers, schedules, team workloads, and recommendations.
- **Context Compaction Engine:** Reduces project context by over 90% (stripping redundant narrative text and compiling dense key-value status tables) to reliably operate within strict LLM token and rate limits (e.g. Groq 8,000 TPM limit).
- **Persistent Chat History:** Scoped per-project chat session persistence across page navigation and browser reloads.
- **Rich Markdown Rendering:** Formatted chat rendering supporting tables, syntax-highlighted code blocks with copy actions, bullet lists, blockquotes, and status badges.

---

## Dashboard Analytics

The workspace overview (`frontend/src/workspace/DashboardCharts.tsx`) features seven interactive visualizations powered by live workspace state, Recharts, and custom SVG graphics—three redesigned core views and four newly introduced charts:

### Redesigned Core Graphs

1. **Project Progress (`ProjectProgressGraph`)**
   - Layered SVG liquid-wave hero landscape paired with an animated gradient progress track.
   - Displays hour-weighted completion split across completed task effort, partial in-progress credit, and remaining scope alongside completed task counts and logged-vs-estimated hours.
   - Interactive legend pills and progress segments display per-segment breakdowns on hover or selection.

2. **Actual vs Planned Progress (`ActualVsPlannedGraph`)**
   - Dual flowing Recharts area chart plotting cumulative planned progress against actual hour-weighted progress across scheduled weeks (also displayed on `Progress & Timeline`).
   - Highlights latest-week progress variance (`ahead`, `behind`, or within `±2 pts` on-track) with interactive curve toggles in the legend and detailed gap tooltips.

3. **Schedule Health (`ScheduleHealthGauge`)**
   - Animated 240-degree radial SVG gauge rendering the composite `overview.health` score and healthy, warning, or critical status indicator.
   - Interactive breakdown selectors (`Schedule`, `Delivery`, and `Resources`) explain underlying delayed tasks, blockers, and capacity pressure, with direct drill-through to the top delayed or upcoming task.

### Newly Added Graphs

4. **Task Status Distribution (`TaskStatusDonutGraph`)**
   - Interactive layered donut visualization grouping operational tasks into `Completed`, `In Progress`, `Pending`, and `Blocked`.
   - Displays counts, percentages, hour totals on hover, and a center focus readout; clicking any slice or legend entry filters matching tasks in-card with direct navigation to `Tasks & Assignments`.

5. **Team Workload Distribution (`TeamWorkloadGraph`)**
   - Horizontal Recharts spectrum bar chart comparing member utilization against a `100%` capacity threshold line.
   - Supports sorting (`Utilization`, `Assigned tasks`, `Name`), filtering (`All`, `Project team`, `Overloaded`, `<75% load`), member-level completed-vs-active tooltips, an unassigned task queue pill, and click-to-inspect task drill-downs.

6. **Project Risk Trends / Current Risk Pulse (`ProjectRiskGraph`)**
   - Interactive severity-stacked bar chart (`Critical`, `High`, `Medium`, `Low`) combining live monitoring alerts and planning risk-register items with source filters (`Combined`, `Monitoring`, `Plan risks`), an optional resolved-alert toggle, and severity drill-down links.
   - **Data note:** The backend does not persist daily historical risk-score snapshots, so this chart honestly presents the live alert and planning-risk profile rather than fabricating a multi-day trend series.

7. **Task Completion Velocity (`CompletionVelocityGraph`)**
   - Interactive Recharts area chart offering two lenses: **By Date** (`7D`, `14D`, `30D`, `All` time-window filters aggregated from completed tasks) and **By Schedule Week** (planned target-week hours compared against completed task hours).
   - **Data note:** Date-based velocity is derived directly from `TaskRow.updated_at` timestamps on completed tasks rather than a separate historical event stream; when fewer than two distinct completion dates exist, the UI states this explicitly and surfaces the schedule-week comparison lens instead of synthesizing artificial history.

---

## Theme & Visual Design

AIPlanX implements the **Royal Spectrum — Liquid Motion** visual identity across workspace navigation, top bar, cards, forms, empty states, and dashboard charts (`frontend/src/index.css`, `frontend/src/components/ui/AmbientArtwork.tsx`):

- **Dark Theme (`Royal Spectrum`):** Deep royal-purple and plum surfaces paired with purposeful violet, lavender, electric blue, magenta, teal, coral, mint, and gold accents plus subtle non-interactive liquid-inspired SVG ambient artwork behind workspace content and empty states.
- **Light Theme (`Pearl Lavender`):** Predominantly pure-white cards and inputs over a soft pearl backdrop, paired with a pale-lavender sidebar, gentle lavender secondary and active navigation highlights, soft lavender-gray dividers, subtle shadows, and tuned Royal Spectrum accents so all seven dashboard charts remain crisp in daylight.
- **Theme System & Accessibility:** Persisted light/dark/system theme preference via `ThemeProvider`, consistent CSS custom property theming, responsive tablet/mobile grids, keyboard-accessible controls, and `@media (prefers-reduced-motion: reduce)` support.

---

## System Architecture

```mermaid
flowchart TD
    subgraph Client ["Frontend (React 19 + TypeScript + Vite)"]
        UI_Home["Projects & Creation"]
        UI_Studio["AI Planning Studio"]
        UI_Dashboard["Overview & 7 Analytics Charts"]
        UI_Tasks["Tasks, Timeline & Milestones"]
        UI_Team["Team Management"]
        UI_Assistant["AI Assistant Panel"]
    end

    subgraph API ["Backend API (FastAPI)"]
        Router["FastAPI Application (api/main.py)"]
        Service["Business Logic Layer (api/services.py)"]
        Compactor["Context Compactor (utils/assistant_context.py)"]
        Engine["Assignment Engine & Skill Matcher"]
        Scheduler["Work Scheduler (utils/work_scheduler.py)"]
    end

    subgraph LangGraph ["LangGraph Planning Workflow (agents/workflow.py)"]
        Agent_Planner["Planner Agent"]
        Agent_Breakdown["Task Breakdown"]
        Agent_Risk["Risk Analyzer"]
        Agent_Schedule["Schedule Estimator"]
        Agent_Resource["Resource Allocator"]
        Agent_Progress["Progress Tracker"]
        Agent_Rec["Recommendation Agent"]
        Agent_Report["Report Generator"]

        Agent_Planner --> Agent_Breakdown --> Agent_Risk --> Agent_Schedule --> Agent_Resource --> Agent_Progress --> Agent_Rec --> Agent_Report
    end

    subgraph LLM_Provider ["Inference Engine"]
        Groq["Groq API (openai/gpt-oss-120b & 20b)"]
    end

    subgraph Storage ["Data Persistence"]
        DB[(SQLite / SQLAlchemy Store)]
        CSV[(employees.csv Roster)]
    end

    %% Interactions
    Client <-->|REST API / JSON| Router
    Router --> Service
    Service --> Engine
    Service --> Scheduler
    Service --> Compactor
    Compactor -->|Bounded Context Prompt| Groq
    Service -->|Trigger Async Job| LangGraph
    LangGraph <--> Groq
    Service <--> DB
    Service <--> CSV
```

---

## How AIPlanX Works

AIPlanX cleanly separates generative AI planning from operational execution to maintain reliable, verifiable constraints:

1. **Plan Generation (Probabilistic LLM Phase):**
   When a user submits project requirements, an asynchronous LangGraph workflow activates. Specialized agents draft tasks, calculate risk severity, outline sequential dependency paths, and synthesize recommendations into a `ProjectPlan`.
2. **Plan Materialization (Workspace Creation):**
   Upon approval, the `ProjectPlan` is converted into an active workspace stored in the database. Tasks, milestones, and baseline team allocations are persisted as concrete database entities (`tasks`, `projects`, `team_members`).
3. **Execution & Adjustment (Deterministic Engine Phase):**
   During day-to-day operations (progress updates, reassignment, collaborator management, monitoring alerts, milestone tracking, and capacity planning), AIPlanX relies on deterministic Python algorithms rather than LLM calls. This prevents accidental schedule overwrites, capacity violations, or invalid assignments.
4. **Advisory Copilot (Bounded Context Ingestion):**
   When querying the AI Assistant, the context compactor aggregates active tasks, overdue items, blockers, and member workloads into a compact prompt string, ensuring conversational responses remain grounded in live database state.

---

## Scheduling and Assignment Logic

Task assignment and scheduling in AIPlanX are deterministic and governed by standard mathematical rules.

### 1. Skill Matching & Normalization
Skills are normalized via case-folding, whitespace trimming, and alias resolution (e.g., `postgres` $\rightarrow$ `postgresql`, `js` $\rightarrow$ `javascript`, `reactjs` $\rightarrow$ `react`, `py` $\rightarrow$ `python`).

The skill match ratio is defined as:

$$\text{Skill Match} = \frac{|\text{Required Skills} \cap \text{Candidate Skills}|}{|\text{Required Skills}|}$$

- **Qualification Threshold:** A candidate qualifies for a task if $\text{Skill Match} \ge 0.50$ (50%).
- **Empty Prerequisites:** If a task requires no specific skills, all candidates qualify with a score of $1.0$.

### 2. Candidate Recommendation Score
When evaluating qualified candidates for a task, AIPlanX calculates a composite rank:

$$\text{Score} = 0.65 \cdot \text{Skill Match} + 0.25 \cdot \left(1 - \frac{\text{Workload \%}}{100}\right) + 0.10 \cdot \frac{\min(\text{Experience Years}, 7)}{35}$$

- **Skill Match (65%):** Prioritizes candidates with high technical overlap.
- **Availability (25%):** Balances load by favoring candidates with lower current project commitments.
- **Experience (10%):** Weights proven seniority (normalized against standard baseline tenure).

### 3. Work Schedule & Capacity Allocation
- **Standard Availability:** 40 hours per week per full-time resource.
- **Multi-Week Distribution:** Tasks spanning multiple weeks allocate hours across sequential calendar blocks (`WeeklyAllocation`), ensuring individual weekly capacity is not breached.

---

## Technology Stack

### Backend
- **Language & Runtime:** Python 3.10+
- **Web Framework:** FastAPI (Uvicorn ASGI server)
- **Data Validation:** Pydantic v2
- **Database ORM:** SQLAlchemy (SQLite backend)
- **AI Orchestration:** LangGraph, LangChain Groq

### Frontend
- **Framework:** React 19
- **Language:** TypeScript
- **Build Tool:** Vite 8
- **Styling:** Tailwind CSS v4 & CSS Custom Properties
- **Icons & Visuals:** Lucide React, Recharts, Custom SVG Artwork & Radial Gauges

---

## Project Structure

```
AIPlanX/
├── agents/                       # LangGraph multi-agent planning & management AI
│   ├── workflow.py               # StateGraph definition and node sequencing
│   ├── planner.py                # High-level architecture and scope planner
│   ├── task_breakdown.py         # Subtask decomposition agent
│   ├── risk_analyzer.py          # Risk evaluation and mitigation agent
│   ├── schedule_estimator.py     # Milestone and critical path estimator
│   ├── resource_allocator.py     # Team skill and role allocation agent
│   ├── progress_tracker.py       # Execution phase monitor
│   ├── recommendation_agent.py   # Strategy and bottleneck advisor
│   ├── report_generator.py       # Final plan synthesizer
│   └── project_assistant.py      # Context-aware chat assistant agent
│
├── api/                          # REST API layer
│   ├── main.py                   # FastAPI route registrations and lifecycle
│   ├── services.py               # Workspace state, overview & persistence services
│   ├── db_models.py              # SQLAlchemy database tables and schemas
│   ├── settings.py               # Application configuration and environment
│   └── sqlite_store.py           # SQLite persistence implementation
│
├── utils/                        # Deterministic validation, scheduling & analytics engines
│   ├── plan_validator.py         # Pre-workspace project plan integrity validator
│   ├── work_scheduler.py         # Authoritative multi-week capacity & assignment solver
│   ├── skill_matcher.py          # Skill normalization and intersection logic
│   ├── assignment_engine.py      # Candidate scoring and recommendation utilities
│   ├── reassignment_engine.py    # Multi-week aware task reassignment validation
│   ├── monitoring_engine.py      # Deterministic alerts & early-warning rules
│   ├── milestone_engine.py       # Milestone & deliverable lifecycle engine
│   └── assistant_context.py      # Token-budgeted prompt context compaction
│
├── frontend/                     # React 19 TypeScript application
│   ├── src/
│   │   ├── pages/                # Global routes (Projects, Global Team, Settings)
│   │   ├── workspace/            # Workspace views (DashboardCharts, pages, MilestonesPage)
│   │   ├── components/           # UI primitives, AmbientArtwork, MarkdownRenderer, ChatInput
│   │   ├── theme/                # Light (Pearl Lavender) & Dark (Royal Spectrum) providers
│   │   └── api.ts                # Typed client API communication layer
│   ├── package.json              # Frontend dependencies and scripts
│   └── vite.config.ts            # Vite bundler configuration and API proxy
│
├── tests/                        # Comprehensive test suite
│   ├── test_plan_validator.py    # Tests for pre-workspace plan validation
│   ├── test_work_scheduler.py    # Tests for multi-week scheduling & assignment
│   ├── test_monitoring.py        # Tests for deterministic alerts & rules
│   ├── test_milestones.py        # Tests for milestones & deliverables
│   ├── test_api.py               # Integration tests for FastAPI endpoints
│   └── test_assistant_context.py # Tests for token budget compaction
│
├── employees.csv                 # Base global planning roster
├── requirements.txt              # Backend Python dependencies
└── README.md                     # Project documentation
```

---

## Getting Started

### Prerequisites
- **Python:** Version 3.10, 3.11, or 3.12 installed
- **Node.js:** Version 18.x, 20.x, or 22.x with npm installed
- **Groq API Key:** An active API key from [Groq Cloud Console](https://console.groq.com)

---

### Backend Setup

1. **Clone the repository:**
   ```bash
   git clone <repository-url>
   cd AIPlanX
   ```

2. **Create and activate a virtual environment:**
   ```bash
   # On macOS/Linux
   python -m venv venv
   source venv/bin/activate

   # On Windows (PowerShell)
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables:**
   Create a `.env` file in the root directory (refer to [Configuration](#configuration)):
   ```env
   GROQ_API_KEY=your_groq_api_key_here
   AIPlanX_STORE=sqlite
   AIPlanX_DB_PATH=aiplanx.db
   ```

5. **Start the FastAPI backend server:**
   ```bash
   uvicorn api.main:app --host 127.0.0.1 --port 8000 --reload
   ```
   The backend will be live at `http://127.0.0.1:8000` with interactive API docs at `http://127.0.0.1:8000/docs`.

---

### Frontend Setup

1. **Navigate to the frontend directory:**
   ```bash
   cd frontend
   ```

2. **Install dependencies:**
   ```bash
   npm install
   ```

3. **Run the development server:**
   ```bash
   npm run dev
   ```
   The frontend application will be accessible at `http://localhost:5173`. Requests to `/api` are automatically proxied to `http://127.0.0.1:8000`.

---

## Configuration

AIPlanX is configured via environment variables placed in a root `.env` file.

| Variable | Type | Default | Description |
|---|---|---|---|
| `GROQ_API_KEY` | String | *(Required)* | Groq API authentication key for LLM inference. |
| `GROQ_MODEL` | String | `openai/gpt-oss-120b` | Primary LLM model for planning, risk analysis, and assistant. |
| `GROQ_TASK_BREAKDOWN_MODEL` | String | `openai/gpt-oss-20b` | Specialized model for high-throughput task decomposition. |
| `AIPlanX_STORE` | String | `sqlite` | Persistence backend (`sqlite` or `memory`). |
| `AIPlanX_DB_PATH` | String | `aiplanx.db` | File path for SQLite database storage. |
| `CORS_ORIGINS` | String | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated list of allowed CORS origins. |

---

## Usage Guide

1. **Initiate a Project Plan:**
   - Open `http://localhost:5173` in your browser.
   - Click **Create Project Plan** and input project goals, constraints, domain requirements, and delivery milestones.
   - Monitor the real-time pipeline status as each LangGraph agent processes the plan.
2. **Review and Launch Workspace:**
   - Inspect the generated plan report, task list, risk mitigations, and team roster.
   - Click **Open Workspace** to materialize the plan into an operational project.
3. **Manage Tasks, Analytics, Milestones & Team:**
   - Switch between **Overview**, **Tasks & Assignments**, **Progress & Timeline**, **Milestones & Deliverables**, **Team**, **Reports & Analysis**, and **Activity History**.
   - Use the **Overview** dashboard's interactive charts to inspect effort-weighted completion, planned-vs-actual variance, schedule health drivers, status counts, team utilization, risk severity, and completion velocity.
   - Click any task to update completion percentage, log actual hours or blockers, reassign ownership (validated against skill match and weekly capacity), or attach collaborators.
4. **Consult the AI Assistant:**
   - Open the **AI Assistant** panel inside the workspace.
   - Ask operational questions such as *"Which tasks are currently blocked?"*, *"Who has available capacity next week?"*, or *"Summarize high-severity risks."*

---

## Planned Enhancements

- **Historical Time-Series Snapshots:** Persist periodic risk-score and daily completion telemetry so risk trends and velocity charts can reflect full multi-week audit trails without deriving exclusively from live alerts and task `updated_at` timestamps.
- **Enterprise Authentication:** Integration of role-based access control (RBAC) and OAuth providers.
- **External Issue Trackers:** Two-way synchronization with Jira, GitHub Issues, and Linear.
- **Dynamic Resource Leveling:** Automated re-balancing of task timelines based on real-time employee leave and concurrent project commitments.

---

## License

No license currently specified. All rights reserved.
