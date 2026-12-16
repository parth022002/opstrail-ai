# OpsTrail AI — Implementation Baseline (Phase 0 Audit)

**Audit Date:** 2026-12-14  
**Workspace Root:** `OpsTrail Code/` (nested under broader user folder; not an isolated Git root)  
**Target Architecture:** Angular 21 + FastAPI Modular Monolith + Celery/Redis + Standalone `opstrail_analytics` + Local-First Storage  

---

## 1. Environment & Stack Inventory (Measured)

| Component | Baseline Version / Configuration | Status |
|---|---|---|
| **Python Runtime** | Python `3.15.1` (`apps/api/.venv/Scripts/python.exe`) | Verified (`py -0p`) |
| **FastAPI / Pydantic** | `fastapi==0.168.0`, `pydantic==2.14.4`, `pydantic-settings==2.16.4` | Working |
| **ORM & Migrations** | `SQLAlchemy==2.1.10`, `alembic==1.20.1`, `psycopg==3.3.10` (`0001` -> `0003`) | Working |
| **Task Queue & Broker** | `celery==5.7.0`, `redis==8.2.0`, `docker-compose.yml` (`postgres:16-alpine`, `redis:7-alpine`) | Working (`auto` inline fallback when broker absent) |
| **Angular Frontend** | `frontend-angular/` Angular `21.2.27`, Material/CDK `21.2.14`, Plotly `4.3.1`, Vitest `4.1.12`, Playwright `1.66.0`, OpenAPI TS `7.13.0` | Working (3/3 Vitest, typecheck & production build verified; E2E verified) |
| **Legacy Next.js Archive** | `apps/web/` (retained untouched during migration) | Archived reference |
| **Local Ollama CLI** | Not detected on host `PATH` during Phase 0 preflight | Optional runtime; must degrade gracefully |
| **Git Repository Scope** | Parent user profile holds `.git/`; `OpsTrail Code/` is not an independent Git repo | Recorded |

---

## 2. Backend & Analytics Route / Entity Inventory

### Database Tables (`apps/api/app/db/models.py`)
- `workspaces`, `memberships` — tenant scoping, RBAC roles, soft-delete, retention days, optimistic concurrency (`version`).
- `datasets`, `dataset_versions`, `mapping_profiles` — immutable versioning, SHA-256 checksums, `quarantine` -> `approved` storage zones, canonical output keys.
- `analysis_runs` — explicit states (`queued`, `validating`, `processing`, `succeeded`, `succeeded_with_warnings`, `failed`, `cancelled`), correlation IDs, attempt counts, run signatures, result manifests.
- `findings`, `improvement_actions`, `intervention_reviews`, `report_exports`, `audit_events` — evidence-backed findings, human-controlled improvement lifecycle, before/after non-causal reviews, signed/expiring exports, append-only audit log.
- `model_versions`, `scenario_runs`, `ai_interaction_logs` — P1 gated tables (`FEATURE_*` defaults `False`).
- `idempotency_records`, `job_outbox` — durable retry/idempotency and task dispatch tracking.

### API Surface (`contracts/openapi/openapi.json` — 48 baseline paths)
- **System / Auth / Workspaces:** `/health`, `/api/v1/health`, `/api/v1/ready`, `/api/v1/system/gates`, `/api/v1/auth/me`, `/api/v1/auth/demo-role`, `/api/v1/workspaces*`, `/api/v1/workspaces/{id}/members*`, `/api/v1/workspaces/{id}/audit-events`.
- **Datasets & Readiness:** `/api/v1/workspaces/{id}/datasets`, `/api/v1/datasets/{id}`, `/api/v1/datasets/{id}/versions`, `/api/v1/datasets/{id}/mapping`, `/api/v1/datasets/{id}/readiness`, `/api/v1/datasets/{id}/preview`.
- **Analysis Runs & Process Intelligence:** `/api/v1/analysis-runs*`, `/process`, `/variants`, `/metrics`, `/cases/{case_ref}/timeline`, `/cancel`, `/retry`, `/runs/recover-stale`, `/metrics/dictionary`.
- **Investigations, Improvements, Reports:** `/api/v1/analysis-runs/{id}/investigation-candidates`, `/api/v1/analysis-runs/{id}/findings`, `/api/v1/investigations`, `/api/v1/findings*`, `/api/v1/improvement-actions*`, `/api/v1/intervention-reviews`, `/api/v1/reports*`.
- **Gated P1 Endpoints (Default Disabled `403`):** `/api/v1/prediction/train`, `/api/v1/analysis-runs/{id}/prediction`, `/api/v1/simulation/run`, `/api/v1/analysis-runs/{id}/simulations`, `/api/v1/ai/ask`, `/api/v1/ai/benchmark`.

### Angular Route Map (`frontend-angular/src/app/app.routes.ts`)
- Marketing (`/` + `product`, `how-it-works`, `use-cases/it-service-desk`, `resources/*`, `trust`, `about`, `contact`, `privacy`, `terms`): **Working**
- Workspace & Onboarding (`/app`, `/app/datasets/:id/readiness`): **Working**
- Runs & Process Discovery (`/app/analysis`, `/app/analysis/:runId/{overview,operations,variants}`): **Working**
- Investigations & Improvements (`/app/analysis/:runId/investigations`, `/app/investigations/:id`, `/app/improvements`, `/app/reports`): **Working**
- Settings (`/app/settings`): **Partial** (needs Zero-Cost Cost Guard, local Ollama health & opt-in AI controls)
- P1 Advanced (`/app/advanced/risk-scenarios`): **Gated (`p1GateGuard`)** (needs interactive Local AI Copilot panel with human-in-the-loop approval once enabled)

---

## 3. Baseline Test & Tooling Execution (Before Zero-Cost Edits)

| Check | Command | Outcome | Notes |
|---|---|---|---|
| `analytics` pytest | `apps\api\.venv\Scripts\python.exe -m pytest analytics\tests -q` | **3 passed** (`9.10s`) | All golden fixture tests passing |
| Ruff linter | `apps\api\.venv\Scripts\python.exe -m ruff check apps\api analytics` | **Passed** | Zero lint errors |
| Angular typecheck | `npm run typecheck` (`frontend-angular/`) | **Passed** | Clean TypeScript strict check |
| Angular unit tests | `npm run test` (`frontend-angular/`) | **3 passed** (`43.55s`) | Vitest 4.1.12 |
| Docker Compose validation | `docker compose config --quiet` | **Exited 125** | Invalid flag (`--quiet` vs `-q`) and restricted `~/.docker/config.json` in sandbox |

---

## 4. Zero-Cost & Capability Gaps Remediated in This Work

1. **Paid Cloud Dependencies Present:** `apps/api/pyproject.toml` included `google-genai>=1.0,<2`; `apps/api/app/core/config.py` and `apps/api/app/modules/ai/service.py` contained `GEMINI_API_KEY`, `OPENAI_API_KEY`, `OPENAI_BASE_URL=https://api.openai.com/v1`, and `LLM_MODEL=gemini-2.5-flash`. **Action:** Removed `google-genai` & cloud defaults; replaced with Cost Guard (`COST_MODE=zero_cost`, `ALLOW_PAID_PROVIDERS=false`, `ALLOW_CLOUD_LLM=false`, loopback/host-gateway-only Ollama adapter).
2. **Missing Pandera & DuckDB Layer:** Analytics used pandas without formal DataFrame contract enforcement (`pandera`) or local columnar analytical SQL engine (`duckdb`). **Action:** Added Pandera validation schemas + DuckDB query layer over canonical normalized artifacts (`Parquet` / `CSV.gz` fallback).
3. **Missing Controlled LangGraph Agent & Approval Checkpoints:** AI analyst used direct single-turn helper without explicit graph orchestration, persistent checkpoint interrupt, or approve/reject confirmation flow. **Action:** Built single controlled `langgraph` workflow with durable DB-backed approval checkpoints (`AiApprovalThread`) and OpenTelemetry local tracing.
4. **Missing Zero-Cost Docs & UI Controls:** Added required `docs/` artifacts, OpenTelemetry local spans, optional Compose profiles (`ollama`, `langfuse`), and Angular Copilot + Cost Guard Settings UI.
