# OpsTrail AI — Comprehensive Proof of Concept (POC) Project Report

**Project Title:** OpsTrail AI — *Trace Every Process. Improve Every Outcome.*  
**Domain:** IT Incident & Service Operations Process Intelligence, Governance, and Local-First AI Analytics  
**Report Date:** December 16, 2026  
**Developer & Rights Owner:** **Parth Ahuja**  
**Legal & Release Notice:** *All rights limited to the developer. Proof of Concept (POC) only — not a final production release.*

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Problem Statement & Operational Pain Points](#2-problem-statement--operational-pain-points)
3. [Proposed Solution & Core Innovations](#3-proposed-solution--core-innovations)
4. [Target Personas & Role-Based Access Control (RBAC)](#4-target-personas--role-based-access-control-rbac)
5. [End-to-End Methodology & User Journey](#5-end-to-end-methodology--user-journey)
6. [System & Technical Architecture](#6-system--technical-architecture)
7. [Governed KPI Dictionary (M01–M17) & Data Lineage](#7-governed-kpi-dictionary-m01m17--data-lineage)
8. [AI Process Analyst, Agentic RAG, Prediction & Simulation](#8-ai-process-analyst-agentic-rag-prediction--simulation)
9. [Live Application Walkthrough & Screenshots](#9-live-application-walkthrough--screenshots)
10. [Security, Privacy, Zero-Cost & Licensing Controls](#10-security-privacy-zero-cost--licensing-controls)
11. [Deployment Topologies (Local-First & Free Cloud Tier)](#11-deployment-topologies-local-first--free-cloud-tier)
12. [Verification, Testing & Acceptance Evidence](#12-verification-testing--acceptance-evidence)
13. [Known Limitations (POC Scope) & Future P2 Roadmap](#13-known-limitations-poc-scope--future-p2-roadmap)

---

## 1. Executive Summary

**OpsTrail AI** is a full-stack Proof of Concept (POC) process intelligence platform designed to transform raw IT incident and service-desk event logs into **reproducible directly-follows process maps (DFGs)**, **17 governed KPI metrics (`M01`–`M17`)**, **Pandera-validated data quality reports**, **evidence-backed bottleneck investigations**, and **human-approved operational improvements** — running **100% locally at zero cloud or SaaS API cost by default**, with optional BYOK free-tier cloud deployment on **Vercel + Render + Neon**.

Unlike opaque SaaS process-mining tools or ungrounded AI chat wrappers, OpsTrail AI enforces strict engineering, mathematical, and security separation:
- **Deterministic Computation First:** Numerical KPIs, process discovery edges, variant frequencies, and cohort deltas are calculated deterministically by `opstrail_analytics` (DuckDB + Pandera + PyArrow + pure-Python `defusedxml` XES ingestion) with zero LLM involvement.
- **Zero-AGPL Compliance:** `pm4py` (`AGPL-3.0-or-later`) was explicitly removed and replaced with native `defusedxml` (`PSFL`) IEEE 1849 XES parsing.
- **Controlled, Auditable AI:** Both the **LangGraph AI Process Analyst** and the floating **Agentic RAG Project Guide** run over allowlisted read-only analytics/retrieval tools, sanitize untrusted event text inside `<untrusted_event_data>` delimiters, and pause behind explicit human approval checkpoints before mutating improvement records.

---

## 2. Problem Statement & Operational Pain Points

Modern IT Service Management (ITSM) and operations teams record granular ticket lifecycle events across ticketing tools, export spreadsheets, and monitoring pipelines, yet operational leaders repeatedly hit five barriers:

| # | Operational Pain Point | Impact on Incident & Operations Teams |
|---|---|---|
| **1** | **Fragmented, Untrusted Multi-Format Event Logs** | Incident exports arrive as inconsistent `.csv`, `.tsv`, `.xlsx`, `.json`/`.jsonl`, `.parquet`, `.yaml`, `.xml`/`.xes`, or compressed `.gz` dumps with null case IDs, ambiguous timezones, formula-injection payloads (`=CMD(...)`), and dropped events. |
| **2** | **Invisible Process Topology & Rework Loops** | Traditional BI dashboards track coarse monthly averages while missing *process structure*: queue-to-queue "ping-pong" bounces (`M11`), multi-hop handoffs (`M10`), reopen spikes (`M13`), and waiting spells (`M07`) that inflate `P90` tail cycle times. |
| **3** | **Metric Ambiguity & Invented SLA Numbers** | Tools routinely fabricate SLA compliance percentages without true `due_at` timestamps, pause durations (`sla_paused_minutes`), or calendar rules, while blurring **observed** facts with **predicted** or **simulated** projections. |
| **4** | **Insights Disconnected from Governance & Follow-Up** | Root-cause claims remain buried in static slide decks with no trace back to exact `case_id` / `event_id` evidence rows, no accountable action ownership, and no longitudinal comparison after operational changes ship. |
| **5** | **Unsafe & Expensive Cloud AI Integrations** | Naively piping incident descriptions and operational logs to external paid LLM APIs risks recurring cloud bills, PII leakage, prompt injection via ticket text, and hallucinated KPI numbers. |

---

## 3. Proposed Solution & Core Innovations

OpsTrail AI directly solves all five gaps through an integrated, local-first architecture:

1. **Quarantine-First Multi-Format Ingestion (`13+` Formats):**
   Every upload lands in an isolated `quarantine/` storage zone using server-generated UUID keys, undergoes per-format magic-byte sniffing, XML/XES XXE & DTD rejection, Excel macro guards, row/column/byte limits, and deterministic schema mapping before promoting to immutable `approved/` and normalized canonical Parquet (`.csv.gz` fallback).
2. **Versioned, Reproducible Analytics Engine (`opstrail-analytics` v1.0.0):**
   Every analysis run persists its reproducibility fingerprint (`dataset_version`, `mapping_version`, `metric_version`, active filters, timezone basis, and analytics version), ensuring identical outputs across reruns.
3. **Epistemic Truth Badges & Observational Honesty:**
   UI badges and API responses strictly separate `Observed`, `Computed`, `Predicted`, and `Simulated Estimate` values. Cohort comparisons explicitly state sample sizes and report *"associated with"* rather than unsupported causal claims.
4. **Evidence-to-Action Governance with Optimistic Locking:**
   Investigations link directly to source case/event slices. Action proposals flow through an auditable state machine (`draft -> reviewed -> approved -> in_progress -> completed -> review_due -> closed`) protected by `If-Match` version locking and an append-only `AuditEvent` log.
5. **Dual-Mode Zero-Cost / Hybrid-BYOK AI + Agentic RAG Guide:**
   - **Zero-Cost Default (`COST_MODE=zero_cost`):** Uses local **Ollama (`qwen3:4b`)** and rejects any public cloud LLM endpoint.
   - **Opt-In Cloud Showcase (`COST_MODE=hybrid_byok`):** Supports free-tier BYOK failover across `Groq`, `OpenRouter`, and `Gemini` strictly server-side behind rate, sanitization, and `ALLOW_PAID_PROVIDERS=false` guards.
   - **Agentic RAG Project Guide (`langchain-core` + `langgraph`):** Always-accessible floating guide indexing `README.md`, `docs/**/*.md`, `M01`–`M17`, and workspace-approved SOP runbooks via a self-grading query-rewrite retrieval loop.

---

## 4. Target Personas & Role-Based Access Control (RBAC)

Permissions are enforced authoritatively server-side in [`apps/api/app/core/permissions.py`](../apps/api/app/core/permissions.py) (`require_workspace`). Non-members receive HTTP `404` (preventing tenant enumeration across workspaces), while unauthorized role actions return HTTP `403`.

| Role | Target User | Granted Permissions |
|---|---|---|
| **Owner** | Platform / Operations Admin | `read`, `upload`, `map`, `run`, `investigate`, `action_write`, `export`, `manage_members`, `delete`, `use_ai`, `use_prediction`, `use_simulation` |
| **Analyst** | Process Mining / Ops Analyst | `read`, `upload`, `map`, `run`, `investigate`, `action_write`, `export`, `use_ai`, `use_prediction`, `use_simulation` |
| **Operations Manager** | Service Desk / Incident Lead | `read`, `run`, `investigate`, `action_write`, `export`, `use_ai`, `use_prediction`, `use_simulation` |
| **Viewer** | Stakeholder / Auditor | `read` |

---

## 5. End-to-End Methodology & User Journey

![OpsTrail AI User Journey Diagram](diagrams/OpsTrail_AI_User_Journey_Diagram.svg)

OpsTrail AI implements a repeatable **10-stage closed-loop methodology**:
1. **Workspace & Auth Setup:** Create or select a scoped workspace (or load the 1-click **Synthetic IT Showcase** containing Q3 baseline + Q4 follow-up runs).
2. **Quarantine Upload:** Submit event logs across CSV, TSV, `.xlsx`, JSON/JSONL/NDJSON, Parquet, YAML, XML/XES, `.log`/`.txt`, or `.gz` with server-assigned keys and SHA-256 checksums.
3. **Interactive Schema Mapping & Semantic Confirmation:** Map `case_id`, `activity`, `timestamp`, plus optional `event_id`, `lifecycle`, `activity_instance_id`, `resource`, `queue`, `priority`, `due_at`, and `sla_paused_minutes`.
4. **Pandera Structural & Domain Readiness Audit:** Surface blocking errors, null rates, timezone consistency, duplicate candidates, and semantic readiness (`first_response`, `cycle_time`, `sla_adherence`, etc.) without silently dropping rows.
5. **Immutable Version & Analysis Run Orchestration:** Promote verified sources to `approved/` canonical Parquet and execute tracked `AnalysisRun` state transitions (`queued -> validating -> processing -> succeeded | succeeded_with_warnings | failed | cancelled`).
6. **Process Discovery & Variant Exploration:** Explore Directly-Follows Graphs (SVG + WCAG transition table), loop edges, activity distributions, filter slices (priority/queue/category), and individual case timelines.
7. **Governed KPI Computation (`M01`–`M17`):** Inspect observed counts, medians (`P50`), tails (`P90`), handoff rates, ping-pong rates, rework, and backlog ageing.
8. **Cohort Investigation & Finding Persistence:** Run two-cohort outcome comparisons (e.g., `ping_pong=True` vs `False`) with minimum sample guards and save findings tied to exact source cases.
9. **Human-Approved Improvement Register & Before/After Review:** Advance approved actions through governance states (`If-Match` version lock) and link follow-up runs (`Baseline: 12.79% -> Follow-up: 4.78%`).
10. **Signed Export & Reporting:** Generate formula-neutralized KPI/Evidence CSVs, ReportLab PDF executive summaries, and JSON reproducibility manifests via HMAC-signed short-lived download tokens.

---

## 6. System & Technical Architecture

![OpsTrail AI Project Architecture Diagram](diagrams/OpsTrail_AI_Project_Architecture_Diagram.svg)

### Architectural Layering & Module Boundaries

| Component | Path | Core Technologies | Architectural Responsibilities |
|---|---|---|---|
| **Angular 21 Web Client** | `frontend-angular/` | Angular 21, TypeScript strict, Signals, RxJS, Reactive Forms, Angular Material/CDK, Plotly.js, Playwright | Standalone lazy-loaded SPA; generated OpenAPI DTO types (`openapi-typescript`); correlation/auth/error interceptors; zero direct DB/storage access. |
| **FastAPI Modular Monolith** | `apps/api/app/` | FastAPI, Pydantic v2, SQLAlchemy 2, Alembic (`0001`–`0005`), OpenTelemetry | Versioned `/api/v1` REST API; Cost Guard validator; RBAC & tenant scoping; `Idempotency-Key` & optimistic concurrency; domain modules (`ai`, `analysis_runs`, `datasets`, `improvements`, `investigation`, `knowledge`, `metrics`, `prediction`, `reporting`, `simulation`). |
| **Analytics Package** | `analytics/opstrail_analytics/` | Pandera, DuckDB, PyArrow, NumPy, Pandas, SciPy, `defusedxml` | Web/DB-free analytical package handling schema validation, canonical Parquet normalization, DFG/variant discovery, M01–M17 computation, and cohort comparison. |
| **Async Worker & Transport** | `apps/api/app/jobs/` | Celery + Redis (optional BSD-3-Clause Valkey) or `inline` mode | Executes background validation & analysis jobs; durable job state lives strictly in PostgreSQL alongside `JobOutbox` and stale-run recovery. |
| **Database & Storage** | `apps/api/migrations/` | PostgreSQL 16 / Neon Serverless Postgres (SQLite local dev) + private FS / S3 adapter | Authoritative system of record for metadata, versions, runs, findings, actions, checkpoints, approved SOPs, and `AuditEvent` history. |

*Full design rationale is documented in Architecture Decision Records [`ADR-001` through `ADR-014`](architecture/decisions/).*

---

## 7. Governed KPI Dictionary (M01–M17) & Data Lineage

Every metric is governed by [`analytics/opstrail_analytics/metrics/dictionary.py`](../analytics/opstrail_analytics/metrics/dictionary.py) (`METRIC_VERSION = 1.0.0`):

| ID | Metric Name | Unit | Type | Authoritative Formula & Population Rule |
|---|---|---|---|---|
| **M01** | Cases Created | `cases` | `observed` | Distinct cases with qualifying creation timestamp in selected period. |
| **M02** | Cases Resolved | `cases` | `observed` | Distinct cases with qualifying resolution event or `resolved_at` (open cases excluded). |
| **M03** | Weekly Throughput | `cases/week` | `computed` | Completed eligible cases divided by active calendar weeks in period. |
| **M04** | Time to First Response (Median / P90) | `hours` | `computed` | First qualifying response timestamp minus creation timestamp. |
| **M05** | Time to First Assignment (Median / P90) | `hours` | `computed` | First qualifying assignment timestamp minus creation timestamp. |
| **M06** | Case Cycle Time (Median / P90) | `hours` | `computed` | Qualifying resolution timestamp minus creation timestamp across completed cases. |
| **M07** | Inter-Event Waiting (Median / P90) | `hours` | `computed` | Consecutive event timestamp delta within case trace. |
| **M08** | Activity Processing Time (Median / P90) | `hours` | `computed` | Paired activity `complete` minus `start` timestamp matching `activity_instance_id`. |
| **M09** | Queue Residence Time (Median / P90) | `hours` | `computed` | Elapsed time within each contiguous queue assignment spell. |
| **M10** | Handoff Count (Median / Mean) | `handoffs/case` | `computed` | Qualifying queue/team changes per case across eligible queue traces. |
| **M11** | Team Ping-Pong Rate | `%` | `computed` | Eligible cases returning to a previously visited queue after $\ge 1$ intervening queue. |
| **M12** | Escalation Rate | `%` | `computed` | Cases with an explicit `Escalated` event divided by eligible cases. |
| **M13** | Reopen Rate | `%` | `computed` | Resolved cases with an explicit `Reopened` event divided by resolved cases. |
| **M14** | SLA Adherence Rate | `%` | `computed` | Completed cases resolved $\le$ effective `due_at` (with `sla_paused_minutes`) / matured completed cases. |
| **M15** | Open Backlog Ageing (Median) | `hours` | `computed` | Reference cutoff minus creation timestamp for still-open cases. |
| **M16** | Top Variant Concentration | `%` | `computed` | Cases following the #1 canonical activity sequence divided by total cases. |
| **M17** | Rework Rate | `%` | `computed` | Cases with repeated work execution or explicit reopen loop divided by eligible cases. |

---

## 8. AI Process Analyst, Agentic RAG, Prediction & Simulation

### 8.1 LangGraph AI Process Analyst (Single Controlled Graph)
Implemented in `apps/api/app/modules/ai/graph.py` with durable PostgreSQL-compatible checkpointing (`AIConversationThread`):
1. `authorize_request` $\rightarrow$ verifies identity & workspace RBAC.
2. `classify_intent` $\rightarrow$ routes across KPI, bottleneck, variant, timeline, or improvement-draft intents.
3. `call_analytics_tools` $\rightarrow$ invokes strictly allowlisted read-only domain tools (`get_dataset_profile`, `get_kpi_summary`, `get_process_variants`, `get_bottleneck_evidence`, `get_case_timeline`, `compare_process_cohorts`, `draft_improvement_action`).
4. `validate_tool_result` $\rightarrow$ verifies schema, units, and numeric bounds.
5. `compose_answer` & `verify_claims` $\rightarrow$ binds output text strictly to returned tool numbers and strips unsupported causal wording.
6. `prepare_action` $\rightarrow$ `human_approval` interrupt $\rightarrow$ `commit_approved_action` $\rightarrow$ persists database writes **only** after explicit human approval (`POST /api/v1/ai/threads/{id}/approve`) and fresh RBAC verification.

### 8.2 Floating Agentic RAG Project Guide (`langchain-core` + `langgraph`)
Implemented in `apps/api/app/modules/ai/rag_chatbot.py`:
- Indexes built-in guides (`DOC:GUIDE-*`), governed `M01`–`M17` definitions, `README.md`, `docs/**/*.md`, and (for authenticated workspace members only) approved `KnowledgeDocument` SOPs using local TF-IDF (zero external embedding APIs).
- Runs a self-grading LangGraph cycle (`safety_and_plan -> agentic_retrieve -> grade_and_rewrite -> synthesize`), automatically expanding underspecified queries with domain synonyms when pass-1 confidence falls below threshold (`0.22`).

### 8.3 P1-Gated Chronological ML (`scikit-learn`) & `SimPy` Queue Simulation
- **Delay-Risk Prediction:** Enforces chronological train/validation splits and point-in-time checkpoint features to guarantee zero future data leakage; evaluates baseline rule, logistic regression, and histogram gradient boosting; tracks calibration metrics and supports instant model rollback.
- **Discrete-Event Simulation:** Models inter-arrival times, capacity/agent counts, service distributions, and multi-seed Monte Carlo ranges via `SimPy`, labeling every output **Simulated Estimate** with disclosed assumptions.

---

## 9. Live Application Walkthrough & Screenshots

All screenshots below were captured at `1440×900` (`2x`) from the live built Angular 21 + FastAPI showcase running against the synthetic IT Incident dataset (`1,200` baseline cases / `10,304` events + `1,000` follow-up cases):

### Landing Hero & Interactive Process Schematic (`/`)
![OpsTrail AI Landing Hero](screenshots/01-landing-hero.png)

### Workspace Overview & Quarantine Upload (`/app`)
![Workspace Overview and Quarantine Staging](screenshots/02-workspace-overview.png)

### Process Discovery & Directly-Follows Graph (`/app/analysis/:runId/overview`)
*Observed baseline showcase run: `1,200` cases, `10,304` events, `10` distinct activities, `24` process variants.*
![Process Discovery and Flow Map](screenshots/03-process-explorer.png)

### Operations KPI Dashboard (`/app/analysis/:runId/operations`)
*Observed baseline KPI snapshot: `M01` `1,200` cases created, `M02` `1,109` resolved, `M03` `84.35` cases/week, `M04` `0.5h` response, `M05` `1.68h` assignment, `M06` `7.1h` median / `19.74h` P90 cycle time, `M11` `12.79%` ping-pong rate.*
![Operations KPIs M01-M17](screenshots/04-kpi-operations.png)

### Evidence-Backed Cohort Investigations (`/app/analysis/:runId/investigations`)
*Observed cohort comparison: `ping_pong=True` (`n=146`) associated with `27.67h` P90 cycle time vs `14.05h` in `False` (`n=963`, `+13.62h` / `+96.9%`), and `50.00%` vs `7.68%` SLA breach rate.*
![Evidence-Backed Bottleneck Investigations](screenshots/05-investigations-bottlenecks.png)

### Improvement Register & Before/After Observational Comparison (`/app/improvements`)
*Observed longitudinal improvement review tracking `M11` Team Ping-Pong Rate reduction (`Baseline: 12.79% -> Follow-up: 4.78%`).*
![Improvement Actions and Before/After Reviews](screenshots/06-improvements-register.png)

### Gated P1 Workbench (`/app/advanced/risk-scenarios`)
![P1 Delay-Risk Prediction, SimPy Simulation and Copilot](screenshots/07-ai-prediction-simulation.png)

### Floating Agentic RAG Project Guide
![Agentic RAG Project Guide Chatbot](screenshots/08-agentic-rag-guide.png)

---

## 10. Security, Privacy, Zero-Cost & Licensing Controls

- **Zero-Cost Guard (`COST_MODE=zero_cost`):** Startup validation in `apps/api/app/core/config.py` enforces zero paid providers and blocks outbound cloud LLM endpoints when `ALLOW_CLOUD_LLM=false`. Missing local Ollama models degrade gracefully without breaking core analytics.
- **Upload Quarantine & Sanitization:** Rejects oversized files, path traversal, XML external entities/DTDs (`defusedxml`), macro-enabled spreadsheets, and formula-injection prefixes (`=`, `+`, `-`, `@` prefixed cleanly on CSV exports).
- **Privacy & Telemetry Redaction:** Incident notes, emails, and credentials are scrubbed (`redact_text`) before structured logging or LLM prompting; OpenTelemetry writes local spans to `.local-data/traces/otel-spans.jsonl` with `ALLOW_EXTERNAL_TELEMETRY=false`.
- **Fail-Closed Auth & Signed Exports:** `AUTH_MODE=dev_token` and `dev_session` automatically raise configuration errors if `APP_ENV=production` without `oidc_jwks`. File downloads require short-lived HMAC-signed tokens.
- **Third-Party License Hygiene:** Zero AGPL dependencies in runtime or packaging (`pm4py` removed); complete SPDX inventory recorded in [`docs/licensing/THIRD_PARTY_NOTICES.md`](licensing/THIRD_PARTY_NOTICES.md).

---

## 11. Deployment Topologies (Local-First & Free Cloud Tier)

1. **Local Native (Windows PowerShell / Linux / macOS):** Single FastAPI process (`SQLite` + `inline` execution fallback) + Angular dev server + optional local Ollama (`qwen3:4b`). Zero internet access required after installation.
2. **Docker Compose (`docker-compose.yml`):** Full containerized stack (`PostgreSQL 16` + `Redis` + `FastAPI` + `Celery Worker` + `Angular Nginx`) with optional `--profile ollama`, `--profile valkey`, and `--profile langfuse`.
3. **Free Cloud Showcase (`Vercel + Render + Neon`):**
   - **Vercel (`frontend-angular/vercel.json`, `.env.vercel.example`):** Serves the compiled Angular SPA globally.
   - **Render Free Web Service (`render.yaml`, `.env.render.example`):** Hosts FastAPI (`JOB_EXECUTION_MODE=inline`, `COST_MODE=hybrid_byok`) with auto-generated signing secrets.
   - **Neon Serverless Postgres:** Provides pooled runtime `DATABASE_URL` + unpooled `DIRECT_DATABASE_URL` for Alembic migrations.

---

## 12. Verification, Testing & Acceptance Evidence

All checks below were executed cleanly against the repository state after cleanup and documentation indexing updates:

| Verification Gate | Command / Scope | Observed Result |
|---|---|---|
| **Python Static Lint** | `ruff check apps/api analytics` | **Passed** (`All checks passed!`, 0 warnings/errors) |
| **Deterministic Analytics Golden Fixtures** | `pytest analytics/tests` | **4 / 4 passed** (`test_golden_fixtures.py`) |
| **Backend API, Security & AI Suite** | `pytest apps/api/tests` (17 test modules) | **44 / 44 passed** (RBAC matrix, quarantine/XXE/CSV injection, multi-format uploads, correlation/idempotency/concurrency, LangGraph Copilot, Agentic RAG, Phase 6 prediction/SimPy/SOP isolation) |
| **OpenAPI Schema Sync** | `scripts/export_openapi.py` | **Passed** (`57` paths exported to `contracts/openapi/openapi.json`) |
| **Angular TypeScript & Unit Tests** | `npx tsc --noEmit` & `npx ng test --watch=false` | **7 / 7 passed** (`app.spec.ts` covering shells, footers, badges, process map, gates, and unified single theme) |
| **Angular Production Bundle** | `npx ng build --configuration=production` | **Passed** (`dist/frontend-angular` generated cleanly) |
| **Playwright Browser E2E** | `p0-workflow.spec.ts`, `copilot-approval.spec.ts`, `phase6-advanced.spec.ts` | **3 / 3 suites passed** (full upload -> map -> run -> discovery -> KPIs -> findings -> actions -> Copilot approval -> ML train/rollback -> SimPy -> SOP search) |
| **Secret & Integrity Scan** | Cached-diff pattern scan + README link resolver | **`SECRET_HITS= []`**, **`MISSING_LINKS= []`** |

---

## 13. Known Limitations (POC Scope) & Future P2 Roadmap

### Current POC Limitations
- **Identity Provider Binding:** `AUTH_MODE=oidc_jwks` is scaffolded to fail closed in production, but no managed external OIDC tenant (Auth0/Keycloak/Entra) is provisioned in this POC; live showcase uses isolated `dev_session` / `dev_token` personas.
- **Free-Tier Inline Job Mode:** On free single-container cloud hosts (e.g., Render Free Web Service), background execution runs in `inline` mode with local `/tmp/opstrail-data` ephemeral storage rather than persistent S3 + dedicated Celery worker dynos.
- **Synthetic Benchmark Data Only:** All bundled datasets (`data/samples/*.csv`) are 100% synthetic IT incident fixtures; real customer PII must never be uploaded until production OIDC and persistent private object storage are configured.

### Planned P2 Evolution
- Read-only ITSM connectors (ServiceNow, Jira Service Management) with scheduled incremental refresh.
- Object-centric process mining extensions across multi-ticket incident/change/problem relationships.
- Dedicated managed worker autoscaling and immutable S3 WORM retention policies.

---

**Developed by Parth Ahuja** · *All rights limited to the developer. Proof of Concept (POC) only — not a final production release.*
