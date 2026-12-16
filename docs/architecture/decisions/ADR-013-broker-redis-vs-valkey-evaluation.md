# ADR-013: Task Broker Evaluation — Redis vs. Valkey (BSD-3-Clause)

**Status:** Accepted (Retain Redis dev default; document Valkey OSS migration path)  
**Date:** 2026-12-14  
**Context:** Baseline `docker-compose.yml` uses `redis:7-alpine` alongside `celery[redis]==5.7.0` and `redis==8.2.0` Python client. Zero-Cost Spec §2 recommends evaluating **Valkey (`BSD-3-Clause`)** before making a broker switch and never changing working infrastructure without compatibility proof.

## Decision
1. **Keep existing Celery + Redis (`redis:7-alpine` / `BROKER_URL=redis://...`)** as the baseline tested transport for `JOB_EXECUTION_MODE=auto|celery` because existing worker dispatches and `/api/v1/ready` checks are verified against `redis` Python client `8.2.0`.
2. **Add an optional `valkey` service (`valkey/valkey:8-alpine`, `BSD-3-Clause`)** behind Compose profile `--profile valkey` (and document wire-compatible `BROKER_URL` switch) so teams requiring strictly permissive BSD-3-Clause broker images in self-hosted distributions can swap `redis` -> `valkey` without changing Celery code once they run container smoke tests (`celery -A app.jobs.celery_app inspect ping`).
3. Do not add RabbitMQ, Kafka, or separate message buses in Phase 0–6 (modular monolith discipline).
