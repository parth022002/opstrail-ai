# Architecture — OpsTrail AI

## Decision
OpsTrail AI runs as a **modern Angular + TypeScript SPA** backed by a **FastAPI modular monolith**, a **separately deployed Celery analytics worker**, a standalone versioned Python analytics package (**`analytics/opstrail_analytics/`**), PostgreSQL as system of record, Redis as queue transport, and private object storage (`quarantine/` -> `approved/` zones). See `docs/decisions/ADR-001` through `ADR-009` for full architectural rationale.

## Runtime Flow
1. **Angular (`frontend-angular/`)** renders standalone lazy-loaded routes, Material/CDK components themed with OpsTrail tokens, Typed Reactive Forms, Signals UI state, RxJS polling, and lazy-loaded Plotly.js charts. It communicates exclusively with FastAPI `/api/v1` via OpenAPI-generated TypeScript types (`contracts/openapi/openapi.json` -> `src/app/api/openapi.types.ts`) and correlation/auth/error interceptors.
2. **FastAPI Modular Monolith (`apps/api/`)** authenticates actors, enforces workspace RBAC (`owner`, `analyst`, `operations_manager`, `viewer`) and tenant scope on every query, handles `Idempotency-Key` and optimistic concurrency `version` (`If-Match` / `409 Conflict`), validates uploads, records `JobOutbox` + PostgreSQL state, and enqueues Celery tasks with `X-Correlation-ID`.
3. **Quarantine & Private Storage Lifecycle:** Uploads stage to `workspaces/{workspace_id}/quarantine/{dataset_id}/{version_id}/` for magic-byte/XXE/column/row/quota checks, then promote upon validation to immutable `workspaces/{workspace_id}/datasets/{dataset_id}/versions/{version_id}/approved.*` and normalized canonical storage (`canonical.parquet` / `canonical.csv.gz`).
4. **PostgreSQL & Celery/Redis:** `AnalysisRun` state (`queued -> validating -> processing -> succeeded | succeeded_with_warnings | failed | cancelled`) and reproducibility manifests live authoritatively in PostgreSQL. Workers are idempotent and support stale-job recovery and safe retry.
5. **Versioned Analytics Package (`analytics/opstrail_analytics/`):** Pure Python (`pandas`, `numpy`, `scipy`) package with zero web/DB dependencies, covered by deterministic golden fixtures.
6. **Gated P1 Capabilities:** `FEATURE_DELAY_RISK`, `FEATURE_SCENARIO_SIMULATION`, `FEATURE_AI_ANALYST`, and `FEATURE_CONFORMANCE` default to `false` until evaluation, leakage audit, safety, and human-oversight gates pass.

## Repository Layout & Module Ownership
- `frontend-angular/`: Target Angular 21 application + Playwright E2E suite.
- `apps/web/`: Preserved Next.js migration reference (frozen until P0 sign-off).
- `analytics/opstrail_analytics/`: Versioned analytics (`ingestion`, `normalization`, `process_mining`, `metrics`, `evidence`).
- `apps/api/app/modules/`: `identity_access`, `workspaces`, `datasets`, `mappings`, `validation`, `analysis_runs`, `process_mining`, `metrics`, `investigations`, `improvements`, `reports`, `audit_governance` (+ P1-gated `prediction`, `simulation`, `ai`).
- `contracts/`: `openapi/openapi.json` and `event-schema/canonical_event.schema.json`.
- `docs/architecture/` & `docs/decisions/`: Inventory/gap assessment and `ADR-001`–`ADR-009`.
