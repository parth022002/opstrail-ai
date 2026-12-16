# Repository Inventory & Architecture Gap Assessment

**Date:** 2026-12-13  
**Authoritative Baselines:**
- `OpsTrail_AI_Product_Development_Requirements_Document_v1.0.docx` (PDRD v1.0)
- `OpsTrail_AI_Security_Privacy_and_Safety_Requirements_v1.0.docx` (Security v1.0)
- `OpsTrail_AI_Technology_Architecture_Change_Proposal_v1.0.docx` (Architecture Change Proposal v1.0)
- `OpsTrail_AI_Brand_Guidelines.docx`

---

## 1. Current Repository Inventory

| Area | Current Location & Contents | Observed State |
|---|---|---|
| **Backend API & Worker** | `apps/api/` (`app/main.py`, `app/api/routes.py`, `app/schemas.py`, `app/core/{config,auth,permissions}.py`, `app/db/{base,models,session}.py`, `app/analytics/{canonical,process_mining,validation}.py`, `app/jobs/{celery_app,tasks}.py`, `app/modules/{ai,eventlog,improvements,investigation,metrics,prediction,reporting,simulation}/`, `app/services/{audit,demo_seeder,event_reader,storage}.py`, `migrations/versions/{0001_initial,0002_full_poc}.py`) | Working Python 3.15 + FastAPI + SQLAlchemy 2 + Celery/Redis scaffold with inline fallback and 20 passing Pytest files. Note: `pyarrow` is conditionally skipped on Python 3.15 (`serialize_canonical_frame` falls back to `.csv.gz`). |
| **Existing Frontend (Next.js)** | `apps/web/` (Next.js App Router, React, TypeScript, Tailwind CSS, brand assets in `apps/web/public/brand/`, manual `src/lib/api.ts`) | Built marketing + `/app/*` pages using hand-maintained `apps/web/src/lib/api.ts`. To be **retained untouched as migration archive** until `frontend-angular/` achieves verified P0 parity and explicit sign-off. |
| **Synthetic & Sample Data** | `data/samples/` (`synthetic_incident_events.csv`, `synthetic_incidents_baseline.csv`, `synthetic_incidents_followup.csv`), `scripts/generate_synthetic_datasets.py` | 100% synthetic datasets (zero customer data). Multi-period baseline/follow-up fixtures present. |
| **Documentation & Specs** | `docs/*.md`, `docs/diagrams/*.{svg,png}`, `docs/specifications/*.docx` | Legacy starter docs present; missing `docs/decisions/ADR-*` and `contracts/{openapi,event-schema}`. |
| **Infrastructure & Tooling** | `docker-compose.yml`, `.env.example`, `Makefile`, `.github/workflows/ci.yml`, `scripts/start-dev.{ps1,sh}` | Compose defines `db` (Postgres 16), `redis` (Redis 7), `api`, `worker`, `web` (Next.js). Git repo root currently sits two levels above workspace (`C:\Users\parth`), not inside `OpsTrail Code/`. |

---

## 2. Concise Gap Assessment vs. Baselines

| Domain | Gap / Conflict Identified | Severity | Planned Remediation |
|---|---|---|---|
| **P1 Feature Flags Conflict** | `apps/api/app/core/config.py` sets `FEATURE_DELAY_RISK=True`, `FEATURE_SCENARIO_SIMULATION=True`, `FEATURE_AI_ANALYST=True`, conflicting with `.env.example` (`false`), PDRD release gates, Security v1.0, and Proposal §12. | **High** | Reset defaults in `config.py` to `False`; gate P1 endpoints cleanly with `403` when disabled; adapt P1 unit tests to override via fixture only inside P1 gate tests. |
| **Frontend Technology** | `frontend-angular/` does not exist yet; current UI is Next.js (`apps/web/`) with hand-written DTOs. | **High** | Scaffold `frontend-angular/` (modern Angular 21 standalone, strict TS, Signals, RxJS, Typed Reactive Forms, Angular Material/CDK themed with OpsTrail tokens, Plotly.js, Playwright E2E). |
| **OpenAPI & Contract Discipline** | Many FastAPI routes return untyped dicts instead of Pydantic `response_model`; no `contracts/openapi/openapi.json` export or generated Angular client. | **High** | Add typed response models & unified error envelope `{code, message, request_id, correlation_id, field_errors}`, export `contracts/openapi/openapi.json`, and generate Angular client into `frontend-angular/src/app/api/`. |
| **Modular Monolith Boundaries & Analytics Isolation** | `routes.py` is 1,459 lines mixing HTTP parsing, ORM queries, and storage calls; analytics code lives inside `apps/api/app/` instead of a standalone versioned Python package. | **High** | Extract `analytics/opstrail_analytics/` (`ingestion`, `normalization`, `process_mining`, `metrics`, `evidence`) with deterministic golden fixtures; refactor `apps/api/app/modules/` with strict `router -> application -> domain -> infrastructure` one-way layering. |
| **Upload Quarantine & Storage Zones** | Uploads write directly to `workspaces/.../raw{ext}` without an explicit `quarantine/` staging -> validation/scan -> `approved/` immutable source transition; missing workspace byte quotas and signature sniffing. | **High** | Implement explicit `quarantine/` -> scan/validate -> `approved/` immutable copy & quarantine cleanup; add CSV/XES magic/signature checks, max column/cell/workspace quota bounds, and anti-XSS/XXE/formula protections. |
| **Run State Machine, Idempotency & Concurrency** | `AnalysisRun` uses `ready` instead of `succeeded`/`succeeded_with_warnings` and lacks `validating`, `attempt_count`, `started_at`, `heartbeat_at`, stale-job recovery, and `Idempotency-Key` persistence; `MappingProfile` and `ImprovementAction` lack optimistic `version` checks. | **High** | Standardize states (`queued`, `validating`, `processing`, `succeeded`, `succeeded_with_warnings`, `failed`, `cancelled`), add `IdempotencyRecord` table, `version` optimistic concurrency (`409 Conflict`), and stale-job recovery. |
| **Observability & Correlation IDs** | No `X-Request-ID` / `X-Correlation-ID` propagation across API, Celery tasks, logs, and `AuditEvent`; `/health` does not separate dependency `/ready`. | **Medium** | Add correlation/request-ID contextvar middleware, propagate through Celery headers & `AuditEvent`, add `/api/v1/ready` readiness probe checking DB/storage/queue without topology leakage. |
| **Operational / Git Hygiene** | Project folder is inside a broader parent git repository; CI lacks OpenAPI drift, Angular build/lint/test, and deterministic golden analytics suites. | **Medium** | Update `.github/workflows/ci.yml`, `docker-compose.yml`, and `Makefile` without touching parent git metadata. |
