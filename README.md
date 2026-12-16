# OpsTrail AI — Process Intelligence & Operations Governance Platform

**Tagline:** *Trace Every Process. Improve Every Outcome.*  
**Developer & Rights Owner:** **Parth Ahuja** *(All rights limited to the developer — Proof of Concept (POC) showcase only, not a final production release.)*

[![Angular 21](https://img.shields.io/badge/Frontend-Angular%2021%20%2B%20TypeScript-1EE3B5?style=flat-square&logo=angular&logoColor=white)](frontend-angular/)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI%20%2B%20Python-1AD2F0?style=flat-square&logo=fastapi&logoColor=white)](apps/api/)
[![DuckDB + Pandera](https://img.shields.io/badge/Analytics-DuckDB%20%2B%20Pandera-9872FF?style=flat-square)](analytics/opstrail_analytics/)
[![LangGraph + Ollama](https://img.shields.io/badge/AI-LangGraph%20%2B%20Local%20Ollama-FF8F4C?style=flat-square)](docs/ai/agent-architecture.md)
[![Cost Guard](https://img.shields.io/badge/Cost%20Guard-Zero--Cost%20Default-1EE3B5?style=flat-square)](docs/architecture/decisions/ADR-010-zero-cost-guard-and-local-ollama.md)

OpsTrail AI turns raw IT incident and service-operations event logs into **reproducible directly-follows process maps (DFGs)**, **governed operational KPIs (`M01`–`M17`)**, **Pandera-validated data quality reports**, **evidence-backed bottleneck investigations**, and **human-approved improvement actions** — running **100% locally at zero subscription or cloud AI API fees**, with optional BYOK free-tier cloud deployment on Vercel + Render + Neon.

![OpsTrail AI Landing Hero](docs/screenshots/01-landing-hero.png)

---

## 1. Problem Statement & Motivation

IT service desks and enterprise operations teams generate millions of incident lifecycle events across ticketing platforms, spreadsheets, and system logs, yet operational leaders struggle with five recurring failures:

1. **Fragmented, Untrusted Data Inputs:** Teams receive inconsistent CSV, TSV, Excel (`.xlsx`), JSON/JSONL, XML, Parquet, or IEEE 1849 XES exports with missing timestamps, ambiguous timezones, formula-injection risks, and broken identifiers. Ad-hoc scripts silently drop or mutate rows without preserving audit lineage.
2. **Hidden Operational Bottlenecks:** Standard BI dashboards aggregate ticket averages while hiding *process topology* — multi-team ping-pong reassignments, hidden approval loops, rework cycles, and queue waiting spells that drive tail-latency (`P90`) spikes.
3. **Invented / Unverifiable Metrics:** Many analytics tools guess SLA compliance without explicit `due_at` targets, calendars, or pause rules, conflating elapsed wall-clock time with working time and failing to separate *observed* facts from *predicted* or *simulated* estimates.
4. **Disconnected Insights & No Closed-Loop Governance:** Findings stay trapped in slide decks with no link back to affected case IDs, no formal approval workflow, and no longitudinal comparison to verify whether a process intervention actually changed outcomes.
5. **Unsafe & Costly Cloud AI Wrappers:** Naive AI copilots leak sensitive incident descriptions to external paid LLM endpoints, execute unguarded SQL, or fabricate metric values with no evidence grounding.

### How OpsTrail AI Solves It

OpsTrail AI replaces brittle spreadsheets and black-box SaaS tools with an **end-to-end, local-first, evidence-backed process intelligence pipeline**:

- **Quarantine-First Multi-Format Ingestion:** Every upload lands in an isolated quarantine zone, undergoes magic-byte sniffing, XXE/DTD blocking, Excel macro guards, column/row/quota bounds, and deterministic schema mapping before immutable canonical Parquet persistence.
- **Zero-AGPL Deterministic Process Analytics (`opstrail-analytics`):** Combines **Pandera** validation, **DuckDB** parameterized analytical SQL, and pure-Python **`defusedxml`** IEEE 1849 XES parsing (no `pm4py` AGPL-3.0 dependency) to produce identical results across repeated runs.
- **Explicit Epistemic Governance (`M01`–`M17`):** Every metric carries a versioned formula, eligible denominator rule, caveat disclosure, and badge (`Observed`, `Computed`, `Predicted`, or `Simulated`). SLA adherence (`M14`) never invents missing `due_at` semantics.
- **Controlled AI & Agentic RAG (Zero-Cost Default):**
  - **AI Process Analyst (`LangGraph`):** Single controlled graph (`authorize -> classify -> allowlisted tools -> numeric verification -> human approval interrupt -> audited commit`) running on local **Ollama (`qwen3:4b`)** by default, or opt-in free-tier BYOK (`Groq`, `OpenRouter`, `Gemini`) under `COST_MODE=hybrid_byok`.
  - **Floating Agentic RAG Project Guide (`langchain-core` + `langgraph`):** Self-grading TF-IDF retrieval + query-rewrite loop indexing `README.md`, `docs/**/*.md`, `M01`–`M17`, and workspace-approved SOP runbooks (`/api/v1/assistant/ask`).
- **Gated Predictive & Discrete-Event Simulation:** Chronological, point-in-time leakage-safe `scikit-learn` delay-risk models (with rollback) and multi-seed `SimPy` queue simulations remain gated until evaluation and safety prerequisites pass.

---

## 2. Live Application Tour (Screenshots)

### 2.1 Workspace Home & Quarantine Upload Pipeline
Create scoped workspaces, one-click load the **Synthetic IT Incident Showcase** (baseline Q3 + follow-up Q4 datasets), or upload CSV, TSV, Excel (`.xlsx`), JSON/JSONL/NDJSON, Parquet, YAML, XML/XES, `.log`/`.txt`, or `.gz` logs through quarantine staging.

![Workspace Overview and Secure Quarantine Upload](docs/screenshots/02-workspace-overview.png)

### 2.2 Interactive Process Discovery & Directly-Follows Graph (DFG)
Inspect discovered activity topology across **1,200 cases, 10,304 events, 10 activities, and 24 process variants** (`synthetic_incidents_baseline.csv`), filter by priority/queue/category, detect loop edges visually, or toggle into the WCAG-accessible transition table.

![Interactive Directly-Follows Graph and Process Explorer](docs/screenshots/03-process-explorer.png)

### 2.3 Operations KPI Dashboard (`M01`–`M17`) & Run Lineage
Every KPI card surfaces exact metric version (`v1.0.0`), epistemic classification (`Observed` vs `Computed`), Median (`P50`) and tail (`P90`) distributions, eligible population denominators, and exact calculation formulas backed by DuckDB.

![Operations KPI Dashboard M01-M17](docs/screenshots/04-kpi-operations.png)

### 2.4 Evidence-Backed Bottleneck Investigations
Compare outcome metrics (`M06` P90 Cycle Time, `M14` SLA Breach Rate) across cohorts such as `ping_pong=True` vs `False` or `handoff_band=2+`. Persist findings with exact sample sizes, cohort windows, and source case evidence.

![Evidence-Backed Bottleneck Investigations](docs/screenshots/05-investigations-bottlenecks.png)

### 2.5 Improvement Register & Observational Before/After Reviews
Govern human-owned improvement initiatives across `draft -> reviewed -> approved -> in_progress -> completed -> review_due -> closed` with optimistic concurrency (`If-Match` version locking) and before/after comparisons (`12.79% -> 4.78%` ping-pong rate).

![Improvement Actions and Before/After Reviews](docs/screenshots/06-improvements-register.png)

### 2.6 Gated P1 Workbench: Chronological Delay-Risk ML, SimPy & LangGraph Copilot
Train and evaluate zero-leakage point-in-time `scikit-learn` delay-risk models (with one-click rollback), run multi-seed `SimPy` queue capacity sensitivity experiments (labeled *Simulated Estimate*), manage approved SOP runbooks, and query the tool-grounded LangGraph Copilot.

![P1 Advanced Capabilities, Local AI and Release Gates](docs/screenshots/07-ai-prediction-simulation.png)

### 2.7 Floating Agentic RAG Project Guide (`langchain-core` + `langgraph`)
Always available from the bottom-right launcher across both public and workspace views — answers usage, architecture, KPI, and workspace SOP questions using cited chunks (`DOC:*`) and deep navigation pills.

![Agentic RAG Project Guide Chatbot](docs/screenshots/08-agentic-rag-guide.png)

---

## 3. Architecture & User Journey Diagrams

### System Architecture Diagram
![OpsTrail AI Project Architecture Diagram](docs/diagrams/OpsTrail_AI_Project_Architecture_Diagram.svg)

### End-to-End User Journey
![OpsTrail AI User Journey Diagram](docs/diagrams/OpsTrail_AI_User_Journey_Diagram.svg)

### Technology Stack & Strict Boundaries

| Layer | Technology & Responsibility | Boundary Rule |
|---|---|---|
| **Frontend (`frontend-angular/`)** | **Angular 21** + TypeScript strict mode, standalone lazy routes, Signals, RxJS, Typed Reactive Forms, Angular Material/CDK, lazy-loaded Plotly.js, generated OpenAPI client (`openapi-typescript`) | Communicates **only** with FastAPI `/api/v1`; never accesses PostgreSQL, Redis, or object storage directly. Zero business math in UI components. |
| **API Modular Monolith (`apps/api/`)** | **FastAPI**, Pydantic v2, SQLAlchemy 2, Alembic (`0001`–`0005`), Cost Guard, `X-Correlation-ID` propagation, `Idempotency-Key`, optimistic concurrency (`version` / `If-Match`), OpenTelemetry local spans (`otel-spans.jsonl`) | Authoritative for authentication/RBAC, tenant isolation, quarantine-to-approved file lifecycle, job state, and tool execution. |
| **Analytics Package (`analytics/`)** | Standalone **`opstrail_analytics` v1.0.0**: **Pandera** DataFrame validation, **DuckDB** parameterized SQL over Parquet/`.csv.gz`, pure **`defusedxml`** IEEE 1849 XES parser | Zero web/DB coupling; deterministic golden fixtures ensure repeatable results (`dataset_version + mapping + metric_version + code_version`). |
| **AI & Agentic RAG (`apps/api/app/modules/ai/`)** | Single **LangGraph** Process Analyst (`authorize -> classify -> tools -> verify -> human_approval -> commit`) + **Agentic RAG Guide** (`langchain-core` + `langgraph` + local TF-IDF) + `Ollama` / opt-in BYOK | Never executes arbitrary SQL, Python, or shell commands; treats uploaded event logs as `<untrusted_event_data>`; write actions require explicit human approval. |
| **Worker & Queue** | **Celery + Redis** (optional `BSD-3-Clause` **Valkey** compose profile) + `inline` mode for free single-process deployments | PostgreSQL owns durable `AnalysisRun` lifecycle (`queued -> validating -> processing -> succeeded \| succeeded_with_warnings \| failed \| cancelled`) and stale-job recovery. |
| **Database & Storage** | **PostgreSQL 16** (or Neon Serverless Postgres / SQLite local dev) + local private storage outside web root (optional S3 adapter) | Quarantined uploads promote to immutable `approved/` artifacts + HMAC-signed export downloads (`CSV`, `ReportLab PDF`, `manifest JSON`). |

---

## 4. Governed KPI Dictionary (`M01`–`M17`)

All 17 metrics live in [`analytics/opstrail_analytics/metrics/dictionary.py`](analytics/opstrail_analytics/metrics/dictionary.py) (`METRIC_VERSION = 1.0.0`):

| ID | Metric Name | Unit | Epistemic Type | Definition & Population Scope |
|---|---|---|---|---|
| **M01** | Cases Created | `cases` | `observed` | Distinct cases with qualifying creation timestamp in period. |
| **M02** | Cases Resolved | `cases` | `observed` | Distinct cases with resolution event or `resolved_at` (open cases excluded). |
| **M03** | Weekly Throughput | `cases/week` | `computed` | Completed eligible cases divided by active calendar weeks in period. |
| **M04** | Time to First Response (Median / P90) | `hours` | `computed` | First qualifying response timestamp minus creation timestamp. |
| **M05** | Time to First Assignment (Median / P90) | `hours` | `computed` | First qualifying assignment timestamp minus creation timestamp. |
| **M06** | Case Cycle Time (Median / P90) | `hours` | `computed` | Resolution timestamp minus creation timestamp across completed cases. |
| **M07** | Inter-Event Waiting (Median / P90) | `hours` | `computed` | Consecutive event timestamp delta within ordered case traces. |
| **M08** | Activity Processing Time (Median / P90) | `hours` | `computed` | Paired `complete` minus `start` timestamp matching `activity_instance_id`. |
| **M09** | Queue Residence Time (Median / P90) | `hours` | `computed` | Elapsed time within each contiguous queue assignment spell. |
| **M10** | Handoff Count (Median / Mean) | `handoffs/case` | `computed` | Qualifying queue/team changes per eligible case. |
| **M11** | Team Ping-Pong Rate | `%` | `computed` | Eligible cases returning to a previously visited queue after $\ge 1$ intervening queue. |
| **M12** | Escalation Rate | `%` | `computed` | Cases with an explicit `Escalated` event divided by eligible cases. |
| **M13** | Reopen Rate | `%` | `computed` | Resolved cases with an explicit `Reopened` event divided by resolved cases. |
| **M14** | SLA Adherence Rate | `%` | `computed` | Completed cases resolved $\le$ effective `due_at` (with documented `sla_paused_minutes`). |
| **M15** | Open Backlog Ageing (Median) | `hours` | `computed` | Reference cutoff minus creation timestamp for still-open cases. |
| **M16** | Top Variant Concentration | `%` | `computed` | Cases following the #1 canonical activity sequence divided by total cases. |
| **M17** | Rework Rate | `%` | `computed` | Cases with repeated work execution or explicit reopen loop divided by eligible cases. |

---

## 5. Repository Structure

```text
OpsTrail Code/
├── frontend-angular/            # Angular 21 SPA + Vitest + Playwright E2E + Vercel & Nginx configs
│   ├── src/app/
│   │   ├── api/                 # Generated OpenAPI TypeScript types & typed HTTP service
│   │   ├── core/                # P1 route guards, correlation/auth/error interceptors, theme service
│   │   ├── features/            # Lazy-loaded routes: workspaces, datasets, process discovery,
│   │   │                        #   investigations, improvements, reports, settings, risk-scenarios
│   │   ├── layout/              # Dual-shade Marketing & App workspace shells
│   │   └── shared/components/   # Inline SVG brand logo, DFG process map, Plotly wrapper, RAG chatbot
│   └── e2e/                     # Playwright specs (p0-workflow, copilot-approval, phase6-advanced)
├── apps/api/                    # FastAPI modular monolith + Celery tasks + Alembic migrations (0001..0005)
│   ├── app/
│   │   ├── api/                 # Versioned REST routes (/api/v1)
│   │   ├── core/                # Cost Guard config, auth/RBAC, upload security, OTel, idempotency
│   │   ├── db/                  # SQLAlchemy 2 models, session management, outbox
│   │   ├── modules/             # ai, analysis_runs, datasets, improvements, investigation,
│   │   │                        #   knowledge, metrics, prediction, reporting, simulation
│   │   └── services/            # Quarantine/S3 storage, audit redaction, synthetic demo seeder
│   └── tests/                   # 17 Pytest suites (44 tests covering P0, security, Phase 5-6, RAG)
├── analytics/                   # Versioned standalone analytics package (opstrail-analytics v1.0.0)
│   ├── opstrail_analytics/      # ingestion (Pandera), normalization, process_mining (DuckDB), metrics, evidence
│   └── tests/                   # Deterministic golden fixture tests
├── contracts/                   # Exported OpenAPI 3.1 contract + canonical event JSON Schema
├── data/samples/                # 100% synthetic IT incident CSV fixtures (zero customer data)
├── docs/
│   ├── ai/                      # LangGraph architecture & evaluation plan
│   ├── architecture/            # Baseline, target architecture, API contract & ADRs (ADR-001..014)
│   ├── diagrams/                # Editable SVG architecture & user journey diagrams
│   ├── implementation/          # Phase plan, zero-cost setup, free deployment & user config guides
│   ├── licensing/               # THIRD_PARTY_NOTICES.md + dependency license inventories (Zero AGPL)
│   ├── screenshots/             # Live Playwright captures of all core workflows
│   └── security/                # AI threat model & data-handling controls
├── scripts/                     # OpenAPI exporter, synthetic data generator, Docker dev scripts
├── .env.example                 # Safe local zero-cost configuration defaults
├── .env.render.example          # Render free web service environment template
├── .env.vercel.example          # Vercel frontend API URL template
├── docker-compose.yml           # Local stack + optional --profile ollama / valkey / langfuse
├── Makefile
└── render.yaml                  # Infrastructure-as-code spec for Render free deployment
```

---

## 6. Quick Start Guide

### Option A: Native Local Development (Windows PowerShell — Zero Paid Keys)

1. **Setup Environment & Backend API (`apps/api`):**
   ```powershell
   Copy-Item .env.example .env
   Set-Location apps\api
   .\.venv\Scripts\alembic.exe upgrade head
   Set-Location ..\..
   & "apps\api\.venv\Scripts\uvicorn.exe" app.main:app --app-dir apps\api --reload --host 127.0.0.1 --port 8000
   ```
   *Local defaults use SQLite (`./.local-data` / temp storage) and inline execution when PostgreSQL/Redis aren't running. Swagger UI: `http://127.0.0.1:8000/docs`, Readiness: `http://127.0.0.1:8000/api/v1/ready`.*

2. **Start Angular Frontend (`frontend-angular/`, second terminal):**
   ```powershell
   Set-Location frontend-angular
   npm install --legacy-peer-deps
   npm run generate:api
   npm start
   ```
   Open `http://localhost:4200`, click **Open Workspace -> Load Synthetic IT Showcase**, and explore all analytics immediately.

3. **Optional Local AI (`qwen3:4b` via Ollama on host):**
   ```powershell
   ollama pull qwen3:4b
   $env:AI_ENABLED = "true"
   $env:FEATURE_AI_ANALYST = "true"
   ```
   *If Ollama is absent, deterministic analytics continue unaffected with a clear local-AI status indicator.*

### Option B: Docker Compose (Core Stack & Optional Profiles)

```powershell
Copy-Item .env.example .env
# Core: PostgreSQL 16 + Redis + FastAPI + Celery Worker + Angular Nginx
docker compose up --build

# Optional local Ollama container (~2.5 GB manual pull: ollama pull qwen3:4b)
docker compose --profile ollama up --build

# Optional BSD-3-Clause Valkey broker or self-hosted Langfuse tracing
docker compose --profile valkey up --build
docker compose --profile langfuse up --build
```

### Option C: Free Cloud Showcase Deployment (Vercel + Render + Neon)

- **Step-by-Step Guide:** [`docs/implementation/FREE_DEPLOYMENT_GUIDE.md`](docs/implementation/FREE_DEPLOYMENT_GUIDE.md)
- **Database:** Free serverless **Neon PostgreSQL** (`DATABASE_URL` pooled + `DIRECT_DATABASE_URL` unpooled for Alembic migrations).
- **Backend (`render.yaml` + `.env.render.example`):** Deploys to **Render Free Web Service** with `COST_MODE=hybrid_byok`, `AUTH_MODE=dev_session`, and optional free-tier BYOK keys (`GROQ_API_KEY`, `OPENROUTER_API_KEY`, `GEMINI_API_KEY`).
- **Frontend (`frontend-angular/vercel.json` + `.env.vercel.example`):** Deploys Angular SPA cleanly to **Vercel** with `OPSTRAIL_API_BASE_URL` pointed at your Render backend URL.

---

## 7. Security, Privacy & Cost Guard Controls

- **Zero-Cost Guard (`COST_MODE=zero_cost`):** Rejects paid providers and public internet LLM endpoints by default; permits only loopback/host-gateway Ollama (`localhost:11434` / `host.docker.internal:11434`). Opt-in `hybrid_byok` requires explicit `ALLOW_CLOUD_LLM=true` and `ALLOW_PAID_PROVIDERS=false` guardrails.
- **Upload Quarantine & Input Defense:** Server-generated storage keys (no path traversal), file-size & row/column caps, XXE/DTD rejection for XML/XES, macro blocking for `.xlsx`, and CSV formula neutralization (`'=` prefixing) on exports.
- **Tenant Isolation & Fail-Closed Auth:** Workspace RBAC (`owner`, `analyst`, `operations_manager`, `viewer`) enforced server-side on every query, file download (HMAC-signed short-lived tokens), AI tool call, and SOP search. `AUTH_MODE=dev_token` / `dev_session` refuses startup if `APP_ENV=production` without `oidc_jwks`.
- **Zero-AGPL Compliance:** `pm4py` (`AGPL-3.0-or-later`) was removed cleanly; all `.xes` parsing runs on `defusedxml` (`PSFL`). See [`docs/licensing/THIRD_PARTY_NOTICES.md`](docs/licensing/THIRD_PARTY_NOTICES.md).
- **Secrets & Configuration:** See [`docs/implementation/USER_INPUTS_AND_CONFIG_GUIDE.md`](docs/implementation/USER_INPUTS_AND_CONFIG_GUIDE.md). Never commit `.env` or live keys.

---

## 8. Verification & Test Suite

Run the complete local verification battery in Windows PowerShell:

```powershell
# 1. Backend lint, deterministic golden tests & full API integration tests
& "apps\api\.venv\Scripts\ruff.exe" check apps\api analytics
& "apps\api\.venv\Scripts\pytest.exe" analytics\tests -v
Set-Location apps\api; & ".\.venv\Scripts\pytest.exe" tests -v; Set-Location ..\..

# 2. Verify OpenAPI schema synchronization
& "apps\api\.venv\Scripts\python.exe" scripts\export_openapi.py

# 3. Frontend OpenAPI types, TypeScript strict check, Vitest unit tests & prod build
Set-Location frontend-angular
npm run generate:api
npx tsc --noEmit
npx ng test --watch=false
npx ng build --configuration=production
```

### Verified Test Coverage Status
- **Ruff Lint (`apps/api`, `analytics`):** Passed (`0` issues)
- **Analytics Golden Fixtures (`analytics/tests`):** `4/4` passed
- **FastAPI Backend Suite (`apps/api/tests`):** `44/44` passed (auth/RBAC matrix, security/quarantine, multi-format uploads, correlation/idempotency/optimistic concurrency, LangGraph Copilot & Agentic RAG, chronological ML, SimPy, SOP isolation)
- **OpenAPI Contract Export (`contracts/openapi/openapi.json`):** `57` paths exported & synced with Angular
- **Angular Strict Typecheck (`tsc --noEmit`), Vitest (`app.spec.ts`), & Production Build:** `7/7` unit tests passed; production bundle built cleanly
- **Playwright End-to-End Regression (`e2e/`):** `p0-workflow.spec.ts` (`1/1` passed), `copilot-approval.spec.ts` (`1/1` passed), and `phase6-advanced.spec.ts` (`1/1` passed)

---

## 9. Authoritative Project Documentation

- **Full POC Project Report:** [`docs/POC_PROJECT_REPORT.md`](docs/POC_PROJECT_REPORT.md) *(Problem statement, solution design, KPI dictionary, screenshots, verification evidence & roadmap)*
- **Architecture & Decisions:** [`docs/architecture/target-architecture.md`](docs/architecture/target-architecture.md) · [`docs/architecture/implementation-baseline.md`](docs/architecture/implementation-baseline.md) · [`docs/architecture/api-contract.md`](docs/architecture/api-contract.md) · [`ADR-001`–`ADR-014`](docs/architecture/decisions/)
- **AI & Evaluation:** [`docs/ai/agent-architecture.md`](docs/ai/agent-architecture.md) · [`docs/ai/evaluation-plan.md`](docs/ai/evaluation-plan.md)
- **Deployment & Configuration:** [`docs/implementation/local-zero-cost-setup.md`](docs/implementation/local-zero-cost-setup.md) · [`docs/implementation/FREE_DEPLOYMENT_GUIDE.md`](docs/implementation/FREE_DEPLOYMENT_GUIDE.md) · [`docs/implementation/USER_INPUTS_AND_CONFIG_GUIDE.md`](docs/implementation/USER_INPUTS_AND_CONFIG_GUIDE.md)
- **Security & Licensing:** [`docs/security/ai-threat-model.md`](docs/security/ai-threat-model.md) · [`docs/security/data-handling.md`](docs/security/data-handling.md) · [`docs/licensing/THIRD_PARTY_NOTICES.md`](docs/licensing/THIRD_PARTY_NOTICES.md)

---

**Developed by Parth Ahuja** · *All rights limited to the developer. Proof of Concept (POC) only — not a final production release.*
