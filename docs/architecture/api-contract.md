# API Contract — OpsTrail AI (`/api/v1`)

The authoritative OpenAPI 3.1 contract is exported to [`contracts/openapi/openapi.json`](../../contracts/openapi/openapi.json) via `scripts/export_openapi.py`, and consumed directly by Angular codegen (`npm run generate:api` -> `frontend-angular/src/app/api/openapi.types.ts`).

## Cross-Cutting Protocols
- **Correlation & Request IDs:** Every request propagates `X-Correlation-ID` and receives `X-Request-ID` + `X-Correlation-ID` response headers, matching structured logs and `AuditEvent.metadata_json`.
- **Unified Error Envelope:** All errors return `{code, message, detail, request_id, correlation_id, field_errors}` without stack traces.
- **Idempotency Keys:** Retry-sensitive `POST` endpoints (`/workspaces/{id}/datasets`, `/datasets/{id}/versions`, `/analysis-runs`, `/findings`, `/improvement-actions`, `/intervention-reviews`, `/reports`) honor `Idempotency-Key` (`409` on payload mismatch).
- **Optimistic Concurrency:** Editable resources (`MappingProfile` via `PUT /datasets/{id}/mapping`, `ImprovementAction` via `PATCH /improvement-actions/{id}`) validate `expected_version` / `If-Match` (`409 Conflict` on stale write).

## Core Endpoints (`/api/v1`)
- `GET /health` & `GET /ready` (separated liveness vs dependency readiness probe)
- `GET /system/gates`, `GET /metrics/dictionary`, `GET /auth/me`, `POST /auth/demo-role`
- `GET/POST /workspaces`, `POST /workspaces/demo-showcase`, `GET /workspaces/{id}/overview`, `DELETE /workspaces/{id}`
- `GET/POST/PATCH/DELETE /workspaces/{id}/members*`, `GET /workspaces/{id}/audit-events`
- `POST /workspaces/{id}/datasets`, `POST /datasets/{id}/versions`, `GET /datasets/{id}/preview`, `GET /datasets/{id}/readiness`, `PUT /datasets/{id}/mapping`, `DELETE /datasets/{id}`
- `POST /analysis-runs`, `GET /analysis-runs/{id}`, `POST /analysis-runs/{id}/cancel`, `POST /analysis-runs/{id}/retry`, `POST /workspaces/{id}/runs/recover-stale`
- `GET /analysis-runs/{id}/process`, `/metrics`, `/variants`, `/cases/{case_ref}/timeline`
- `POST /investigations`, `GET /analysis-runs/{id}/investigation-candidates`, `GET /analysis-runs/{id}/findings`, `GET /findings/{id}`, `POST /findings`
- `POST/GET /improvement-actions`, `PATCH /improvement-actions/{id}`, `POST /intervention-reviews`
- `POST/GET /reports`, `GET /reports/{id}/download?token=...` (HMAC-signed download URL)
- `POST /assistant/ask` (Agentic RAG Project Guide + workspace-scoped approved SOP retrieval), `POST/GET /workspaces/{id}/knowledge-docs`, `POST /knowledge-docs/{id}/approve`, `GET /workspaces/{id}/knowledge-docs/search`
- P1-Gated (`403` when `FEATURE_* = false`): `POST /prediction/train`, `GET /analysis-runs/{id}/prediction`, `POST /prediction/{id}/rollback`, `POST /simulation/run`, `GET /analysis-runs/{id}/simulations`, `GET /ai/status`, `POST /ai/ask`, `POST /ai/threads/{id}/approve`, `POST /ai/benchmark`.
