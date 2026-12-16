# OpsTrail AI — Zero-Cost Local-First Target Architecture

**Version:** 1.0  
**Companion Specifications:** PDRD v1.0, Security/Privacy/Safety v1.0, Angular + FastAPI Change Proposal v1.0, Zero-Cost Enhancement Spec v1.0  

---

## 1. Architectural Pattern & Strict Boundaries

OpsTrail AI operates as a **modular monolith API + standalone worker + local-first frontend**, designed to execute at **zero recurring software or API subscription fees** on local hardware or self-hosted infrastructure:

```text
[ Browser: Angular 21 + Signals + RxJS + Plotly.js ]
                    |  (HTTPS / HTTP JSON + Correlation/Request IDs)
                    v
[ FastAPI Modular Monolith (/api/v1) + Cost Guard + OpenTelemetry Local ]
   |-- Auth / Workspace RBAC / Audit / Rate & Quota Enforcement
   |-- Datasets & Quarantine Storage Adapter (./data/private or STORAGE_ROOT)
   |-- Analysis Orchestrator + Job Outbox + Idempotency
   |-- Process Mining / Metrics / Investigation Engine (opstrail_analytics + DuckDB + Pandera)
   |-- Local AI Analyst (LangGraph single controlled graph + Ollama local HTTP/11434)
   |-- P1 Gated Prediction (scikit-learn) & Simulation (SimPy)
                    |                                |
        [ PostgreSQL 16 / SQLite dev ]      [ Celery + Redis (Valkey option evaluated) ]
                    |                                |
        [ Local Private Filesystem: quarantine/ -> approved/ -> parquet|csv.gz + reports/ ]
```

### Non-Negotiable Architecture Rules
1. **Browser Isolation:** Angular talks exclusively to FastAPI `/api/v1`. The frontend never connects to PostgreSQL, Redis, DuckDB files, object storage, or Ollama directly.
2. **Cost Guard Enforcement:** `COST_MODE=zero_cost`, `ALLOW_PAID_PROVIDERS=false`, `ALLOW_CLOUD_LLM=false`, and `ALLOW_EXTERNAL_TELEMETRY=false` are enforced at startup and runtime. Cloud LLM hostnames and paid API providers fail closed (`ValueError` / `403`).
3. **Deterministic Core Independence:** Dataset ingestion, Pandera schema validation, DuckDB analytics, process mining, KPI calculations, evidence findings, improvement register, and exports work 100% deterministically even when `AI_ENABLED=false` or Ollama is offline.
4. **Separate Execution Engines:** Celery + Redis handles heavy asynchronous ingestion, Parquet normalization, process mining, and report generation. LangGraph orchestrates bounded AI analyst reasoning and human-in-the-loop action approvals.
5. **Dual Local AI Checkpointing:** LangGraph state pauses cleanly before write-side effects; approval threads persist in PostgreSQL/SQLite (`ai_approval_threads`) with fresh RBAC re-verification and duplicate-commit protection.

---

## 2. Module Responsibilities

| Module | Layer / Package | Responsibility |
|---|---|---|
| **Ingestion & Validation** | `analytics/opstrail_analytics/ingestion/` | Column suggestions, XES/CSV safe parsing (`defusedxml`), Pandera structural/domain DataFrame validation, issue severity reporting without silent mutation. |
| **Analytical Storage & SQL** | `analytics/opstrail_analytics/process_mining/duckdb_queries.py` | Parameterized DuckDB queries over immutable normalized Parquet (or `CSV.gz` fallback when `pyarrow` unavailable on runtime ABI) with bounded row caps. |
| **API Modules** | `apps/api/app/modules/` | `ai`, `analysis_runs`, `datasets`, `eventlog`, `improvements`, `investigation`, `metrics`, `prediction`, `reporting`, `simulation`. |
| **Observability** | `apps/api/app/core/observability.py` | Correlation/Request ID propagation + OpenTelemetry SDK (`ConsoleSpanExporter` / local JSONL file exporter; external exporters disabled by default). |
| **Angular Features** | `frontend-angular/src/app/features/` | Standalone lazy routes driven exclusively by OpenAPI-generated types (`npm run generate:api`), including Workspace Home, Readiness, Discovery, Investigations, Improvements, Reports, Settings/Cost Guard, and AI Copilot. |

---

## 3. Local Model & Optional Profile Strategy

- **Default State:** `AI_ENABLED=false`, `FEATURE_AI_ANALYST=false`. UI displays: *"Local AI is optional. Analytics work without it. No cloud model is used."*
- **Local Runtime:** Host Ollama (`http://localhost:11434/v1` native or `http://host.docker.internal:11434/v1` from containers) or optional Docker Compose profile `--profile ollama`.
- **Candidate Model:** `qwen3:4b` (Apache-2.0 per Qwen3 model card; ~2.5 GB Q4_K_M weight download). Must be manually pulled (`ollama pull qwen3:4b`); never auto-downloaded or baked into Docker images.
- **Optional Tracing Profile:** Local OpenTelemetry spans are zero-dependency default; self-hosted Langfuse is defined only as an opt-in `--profile langfuse` Compose service with documented hardware overhead.
