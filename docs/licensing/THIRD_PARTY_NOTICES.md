# Third-Party Notices & Software License Inventory

**Generated:** 2026-12-14  
**Machine-Readable Inventory:** [license-inventory.json](./license-inventory.json)  
**Scope:** Backend Python virtual environment (`apps/api/.venv`, 111 third-party distributions + `opstrail-ai-api`), Angular frontend direct dependencies (`frontend-angular/package.json`, 21 packages), and optional runtime components.

---

## 1. PM4Py (`AGPL-3.0-or-later`) Status — Removed in Phase 0

- **Former Optional Package:** `pm4py==2.7.23.12` (`AGPL-3.0-or-later`)
- **Resolved Status:** **Removed completely** from `apps/api/pyproject.toml`, `.github/workflows/ci.yml`, and `apps/api/Dockerfile` per project owner approval.
- **Built-In XES Replacement:** OpsTrail AI parses IEEE 1849 `.xes` logs directly using **`defusedxml` (`PSFL`)** in `apps/api/app/services/event_reader.py`, eliminating AGPL-3.0 network-disclosure obligations cleanly.

---

## 2. Copyleft & Weak-Copyleft Runtime Components

| Package | Version | License | Scope & Compliance Note |
|---|---|---|---|
| `psycopg`, `psycopg-binary` | `3.3.10` | `LGPL-3.0-only` | PostgreSQL driver (`sqlalchemy` DBAPI). Dynamic import under LGPL-3.0 requires preserving user ability to relink/upgrade driver library in distributed binaries. |
| `certifi` | `2026.11.20` | `MPL-2.0` | Mozilla CA bundle; file-level weak copyleft. |
| `meteorjson` | `3.13.0` | `MPL-2.0 AND (Apache-2.0 OR MIT)` | Transitive via `langgraph-sdk`; file-level MPL-2.0 if distributed unmodified/modified. |

---

## 3. Core Permissive Dependencies (New & Existing Highlights)

### Python Analytics, AI & Observability (Backend)
| Package | Version | License | Purpose |
|---|---|---|---|
| `fastapi` | `0.168.0` | `MIT` | Versioned REST API & OpenAPI generation |
| `pydantic` / `pydantic-settings` | `2.14.4` / `2.16.4` | `MIT` | Schema validation & Cost Guard config |
| `SQLAlchemy` | `2.1.10` | `MIT` | PostgreSQL / SQLite ORM |
| `alembic` | `1.20.1` | `MIT` | Schema migrations |
| `celery` | `5.7.0` | `BSD-3-Clause` | Background analytics & export worker |
| `redis` | `8.2.0` | `MIT` | Queue/cache client (Redis or Valkey wire-compatible) |
| `duckdb` *(added)* | `2.0.1` | `MIT` | Local analytical SQL engine on Parquet/CSV.gz |
| `pandera` *(added)* | `0.36.0` | `MIT` | Declarative DataFrame validation schemas |
| `langgraph` *(added)* | `1.3.3` | `MIT` | Single controlled AI workflow & interrupts |
| `opentelemetry-sdk` *(added)* | `1.46.1` | `Apache-2.0` | Local OpenTelemetry tracing SDK |
| `opentelemetry-instrumentation-fastapi` *(added)* | `0.67b1` | `Apache-2.0` | FastAPI request span instrumentation |
| `pandas` / `numpy` / `scipy` / `scikit-learn` | `3.1.2` / `2.5.5` / `1.18.1` / `1.10.0` | `BSD-3-Clause` (+ NumPy notices) | Tabular processing & gated prediction |
| `simpy` | `4.1.2` | `MIT` | Gated discrete-event queue simulation |
| `defusedxml` | `0.7.1` | `PSFL` | XXE-safe XES XML parsing |
| `reportlab` / `pillow` | `5.1.0` / `12.3.0` | `BSD` / `CMU (MIT-like)` | PDF / visual report export |
| `google-genai` *(REMOVED)* | — | — | Removed per zero-cost / no-paid-cloud policy |

### Angular Frontend (`frontend-angular/package.json`)
| Package Scope | Version(s) | License | Purpose |
|---|---|---|---|
| `@angular/*` (`core`, `common`, `router`, `forms`, `material`, `cdk`, `cli`, `build`) | `21.2.x` | `MIT` | Strict standalone Angular SPA + UI primitives |
| `plotly.js-dist-min` | `4.3.1` | `MIT` | Interactive KPI & distribution charting |
| `rxjs` / `typescript` | `7.8.2` / `5.9.3` | `Apache-2.0` | Reactive streams & strict type checking |
| `openapi-typescript` | `7.13.0` | `MIT` | Contract-driven TypeScript DTO generation |
| `vitest` / `@playwright/test` | `4.1.12` / `1.66.0` | `MIT` / `Apache-2.0` | Unit & browser E2E verification |

### Optional Local Model & Infrastructure Notes
- **Ollama CLI / Server:** MIT-licensed local runtime installed optionally by user (`https://ollama.com`).
- **Qwen3-4B (`qwen3:4b`):** Candidate local model; Qwen3 model weights carry `Apache-2.0` license metadata on the upstream model card. Verify exact Ollama library tag/digest locally at pull time (`~2.5 GB` download estimate; not redistributed with this repository).
- **Docker Compose Base Images:** `postgres:16-alpine` (PostgreSQL License), `redis:7-alpine` (`RSALv2 / SSPLv1` or `AGPLv3` depending on Redis 7.4+ upstream vs `valkey/valkey:8-alpine` `BSD-3-Clause` — see `ADR-013`!).
