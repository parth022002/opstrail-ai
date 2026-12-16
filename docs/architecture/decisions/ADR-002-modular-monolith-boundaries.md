# ADR-002: Modular Monolith & Module Ownership Boundaries

- **Status:** Accepted
- **Date:** 2026-12-13

## Context
The starter API (`apps/api/app/api/routes.py`) grew to >1,400 lines mixing HTTP parsing, SQLAlchemy queries, object storage calls, and audit logging. Simultaneously, deterministic process-mining and metric routines lived inside `apps/api/app/`, coupling analytics to the API runtime.

## Decision
1. Organize the backend as an **explicit modular monolith** (`apps/api/app/`) paired with a **separately deployed Celery analytics worker** and a standalone, versioned analytics library (`analytics/opstrail_analytics/`). Do not introduce microservices, Kafka, or Kubernetes.
2. Partition domain capabilities into 12 cohesive modules under `apps/api/app/modules/`:
   `identity_access`, `workspaces`, `datasets`, `mappings`, `validation`, `analysis_runs`, `process_mining`, `metrics`, `investigations`, `improvements`, `reports`, and `audit_governance`.
3. Enforce **one-way internal layering** inside modules:
   - `router` / `api/v1`: HTTP request/response validation, correlation IDs, dependency injection; zero business logic.
   - `application`: Use-case orchestration, transactions, audit emission, idempotency coordination.
   - `domain`: Entities, invariants, state machines, authorization policies.
   - `infrastructure`: SQLAlchemy repositories, local/S3 storage adapters, Celery task dispatchers, OIDC/LLM external adapters.
4. Isolate `analytics/opstrail_analytics/` (`ingestion`, `normalization`, `process_mining`, `metrics`, `evidence`) as an independent installable Python package with zero dependencies on FastAPI, SQLAlchemy, or Angular.
5. **Physical Layout Reconciliation:** Keep `apps/api/` (runtime + Alembic `migrations/`) and `apps/web/` (archived Next.js reference) in place to avoid breaking existing environment paths while adding `frontend-angular/`, `analytics/`, `contracts/`, and `docs/decisions/`.

## Consequences
- Avoids distributed-systems operational overhead while keeping clean module boundaries and allowing unit testing of domain rules and analytics independent of HTTP/DB.
- Cross-module reads/writes must invoke explicit application services/repositories scoped by `workspace_id`.
