# Implementation Status — OpsTrail AI

Updated after Angular migration + modular monolith hardening (`OpsTrail_AI_Technology_Architecture_Change_Proposal_v1.0`).

| Capability | Current State | Verification & Notes |
|---|---|---|
| **Angular Frontend (`frontend-angular/`)** | Implemented (Angular 21 standalone, strict TS, Signals, RxJS, Typed Reactive Forms, Material/CDK theme, Plotly.js lazy charts, OpenAPI types) | Verified via `tsc --noEmit`, Vitest unit tests, `ng build`, and Playwright E2E spec. `apps/web/` Next.js preserved as migration archive pending parity sign-off. |
| **Modular Monolith & Analytics (`opstrail_analytics`)** | Implemented (extracted versioned `analytics/opstrail_analytics` + 12 modular backend boundaries + Alembic `0003_architecture_hardening`) | Golden deterministic fixtures (`analytics/tests/test_golden_fixtures.py`) + API Pytest suite + Ruff lint. |
| **Upload Quarantine & Storage Lifecycle** | Implemented (`quarantine/` -> magic/XXE/column/row/quota check -> `approved/` immutable source + canonical serialization) | Local filesystem adapter + S3 adapter + cascade deletion covering `datasets/` and `quarantine/`. |
| **Run Orchestration, Idempotency & Concurrency** | Implemented (`queued/validating/processing/succeeded/succeeded_with_warnings/failed/cancelled`, `Idempotency-Key`, `If-Match`/`version`, stale-run recovery, `JobOutbox`) | Verified by `apps/api/tests/test_architecture_protocols.py`. |
| **P0 Workflow (Process Discovery, M01–M17, Investigations, Actions, Signed Reports)** | Implemented across FastAPI + Angular | Formula-neutralized CSV, ReportLab PDF, manifest JSON, HMAC-signed downloads. |
| **Production Auth (`oidc_jwks`)** | Fail-closed OIDC adapter scaffolded; `dev_token`/`dev_session` blocked in `production` | Managed OIDC provider/JWKS endpoint keys still required before live customer data. |
| **P1 Capabilities (Delay-Risk, SimPy Simulation, AI Analyst)** | Implemented behind **disabled-by-default** feature flags (`FEATURE_* = false`) | Strictly returns HTTP `403` and shows gated UI status until formal P1 review sign-off. |
