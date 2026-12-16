# ADR-008: Observability, Correlation IDs, Retention & Telemetry Policy

- **Status:** Accepted
- **Date:** 2026-12-13

## Context
Tracing user journeys from Angular HTTP calls through FastAPI handlers, Redis/Celery workers, PostgreSQL updates, and audit logs requires deterministic correlation without leaking ticket text, PII, or tokens.

## Decision
1. **End-to-End Correlation Propagation:**
   - Angular generates/propagates `X-Correlation-ID` on every outbound API request.
   - FastAPI middleware generates a unique `X-Request-ID` per request and preserves/generates `X-Correlation-ID` in response headers, contextvars, structured JSON logs, error envelopes, Celery task headers, and `AuditEvent.metadata_json`.
2. **Structured Redacting Logging:** All API and worker logs emit structured context (`request_id`, `correlation_id`, opaque `workspace_id`, opaque `actor_id`, `run_id`, `module`, `error_code`) filtered through `RedactingLogFilter` so bearer tokens, secrets, email addresses, and raw event rows never appear in logs.
3. **Separated Liveness vs Readiness:**
   - `GET /health` & `GET /api/v1/health`: Lightweight liveness indicator.
   - `GET /api/v1/ready`: Checks PostgreSQL connectivity, private storage writability/availability, and Celery/Redis broker reachability (without exposing credentials or internal hostnames).
4. **Retention & Deletion Verification:** Deleting a dataset or workspace removes DB records, raw/quarantine/approved/canonical objects, cached findings, and generated report exports under audit logging.

## Consequences
- Enables rapid root-cause debugging across async boundaries while upholding Security v1.0 privacy constraints.
