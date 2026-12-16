# ADR-004: PostgreSQL Authoritative Job State, Idempotency & Optimistic Concurrency

- **Status:** Accepted
- **Date:** 2026-12-13

## Context
Redis/Celery provides at-least-once task delivery and can experience duplicate deliveries, worker crashes, or lost publish calls after database commits. Additionally, browser retries on create endpoints or concurrent edits to mappings and improvement actions can corrupt state.

## Decision
1. **PostgreSQL as Source of Truth:** `AnalysisRun`, `DatasetVersion`, `DatasetJobOutbox`, and `ReportExport` rows store authoritative state, stage progress, `attempt_count`, `started_at`, `heartbeat_at`, `correlation_id`, and `safe_error_code`. Redis carries only opaque IDs and correlation metadata—never raw event rows or PII.
2. **Standardized Analysis Run States:**
   `queued -> validating -> processing -> succeeded | succeeded_with_warnings | failed | cancelled`.
   Legal transitions are enforced in `analysis_runs.domain`; terminal states (`succeeded`, `succeeded_with_warnings`, `failed`, `cancelled`) cannot transition silently. Stale active runs exceeding `STALE_RUN_TIMEOUT_SECONDS` without heartbeat are recovered safely to `failed` (`STALE_JOB_TIMEOUT`) or explicitly retried without overwriting prior successful runs.
3. **Outbox / Post-Commit Dispatch & Idempotent Workers:** Commit DB state (and outbox record) before enqueueing Celery tasks; worker execution uses row locking / state checks so duplicate task delivery cannot duplicate findings or corrupt state. Transient transport errors use bounded exponential backoff; permanent validation/schema errors fail immediately without retry.
4. **Idempotency Keys:** Retry-sensitive create endpoints (`POST` dataset upload, dataset version upload, analysis run, report export, finding, improvement action) honor the `Idempotency-Key` HTTP header backed by an `idempotency_records` table scoped by `(actor_id, method, route, idempotency_key)` and request payload SHA-256 hash (`409` on key reuse with different payload).
5. **Optimistic Concurrency:** Editable resources (`Workspace`, `MappingProfile`, `ImprovementAction`) include an integer `version` column checked via request body `version` or `If-Match` header, returning HTTP `409` on mismatch.

## Consequences
- Guarantees consistent workflow semantics across inline dev execution and distributed Celery workers.
- Requires Alembic migration and client handling for `409 Conflict` responses.
