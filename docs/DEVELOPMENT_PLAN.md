# Development plan

## Phase 0 — repository and local environment

- Confirm Docker Compose starts Postgres, Redis, API, worker and Next.js.
- Confirm database migration and health endpoints.
- Use only bundled synthetic sample data.

## Phase 1 — core event-log intake (P0)

- Complete upload streaming, content-signature checks, quotas and error envelopes.
- Build dynamic source-column preview and mapping UI.
- Implement semantic confirmation for activity, lifecycle, timezone, queue, resource and SLA fields.
- Complete validation readiness report and immutable version lifecycle.
- Add known-answer unit/integration fixtures for CSV and XES.

## Phase 2 — process analytics (P0)

- Implement full versioned KPI dictionary, correct eligible populations/denominators and caveats.
- Complete process map, variants and case timeline drill-down.
- Preserve filter signatures and run manifests.
- Add reproducibility tests and performance/resource budgets.

## Phase 3 — evidence-to-action (P0)

- Implement target/reference segment comparison and evidence sampling.
- Persist finding snapshots with source case/event references and limitations.
- Complete improvement register, permissions, audit transitions and intervention reviews.
- Implement safe PDF/CSV exports and authorised download flow.

## Phase 4 — security and privacy production readiness (P0)

- Managed identity, MFA for privileged roles, complete server-side RBAC.
- Private object storage, deletion/retention, backup restore, redacted logs and incident runbooks.
- Privacy notice/legal/DPA review, provider/subprocessor inventory, security regression tests and independent review.

## Phase 5 — gated capabilities (P1, not required for initial MVP)

- AI analyst: provider assessment, masked context, typed tools, 30+ benchmark cases, 100% supported numeric correctness and human confirmation.
- Delay risk: valid SLA semantics, point-in-time features, temporal validation, calibration, model card and monitoring.
- Scenario simulation: measured arrivals/resources/queues/service times/calendars, sensitivity and historical backtest.
