# OpsTrail AI — Incident & Service Operations Process Intelligence

**Tagline:** Trace Every Process. Improve Every Outcome.  
**Developer & Rights Owner:** Parth Ahuja *(All rights limited to the developer — Proof of Concept (POC) only, not a final production release)*

OpsTrail AI transforms IT incident and service-operations event logs (CSV, TSV, Excel `.xlsx`, JSON / JSONL / NDJSON, Apache Parquet, YAML, XML / IEEE 1849 XES, structured `.log`/`.txt`, and `.gz`) into reproducible directly-follows process discovery maps, governed KPI metrics (M01–M17), Pandera-validated data quality reports, DuckDB analytical SQL summaries, evidence-backed bottleneck investigations, closed-loop improvement actions, and signed audit exports—running **100% locally at zero cloud/API subscription cost**.

> **Zero-Cost & Governance Baseline:** Follows `OpsTrail_AI_Product_Development_Requirements_Document_v1.0.docx`, `OpsTrail_AI_Security_Privacy_and_Safety_Requirements_v1.0.docx`, `OpsTrail_AI_Technology_Architecture_Change_Proposal_v1.0.docx`, and `OpsTrail_AI_Zero_Cost_Enhancement_Specification_v1.0.docx`. `COST_MODE=zero_cost` forbids paid API providers and external telemetry by default; `AI_ENABLED`, `FEATURE_DELAY_RISK`, and `FEATURE_SCENARIO_SIMULATION` remain disabled (`false`) until evaluation and safety gates pass.

---

## 1. Technology Stack

| Layer | Implementation |
|---|---|
| **Frontend** | **Angular 21 + TypeScript strict mode** (`frontend-angular/`): standalone components, lazy routes, Signals, RxJS, Typed Reactive Forms, Angular Material/CDK themed with OpsTrail tokens, lazy-loaded Plotly.js, OpenAPI-generated client types (`openapi-typescript`) |
| **API & Modular Monolith** | Python, **FastAPI**, Pydantic v2, SQLAlchemy 2, Alembic (`apps/api/`, migrations `0001`–`0005`), Cost Guard validator, correlation IDs, `Idempotency-Key`, optimistic concurrency, OpenTelemetry local spans (`traces/otel-spans.jsonl`), gated `scikit-learn` Prediction + `simpy` Simulation + approved-only SOP Knowledge retrieval |
| **Analytics Package** | Standalone **`analytics/opstrail_analytics/`** using **Pandera** structural/domain DataFrame validation, **DuckDB** parameterized SQL over Parquet (with `.csv.gz` fallback), and pure **`defusedxml`** IEEE 1849 XES ingestion (zero AGPL dependencies) |
| **Optional Local AI & Agentic RAG** | Single controlled **LangGraph** Process Analyst (`authorize -> classify -> tools -> verify -> prepare_action`) + **Agentic RAG Project Guide** (`langchain-core` `Document` & `@tool`, `langgraph` self-grading & query-rewrite loop, local TF-IDF over `README.md` / `docs/**/*.md` / `M01–M17` / approved SOPs, `/api/v1/assistant/ask`) with loopback **Ollama** (`qwen3:4b` candidate) or opt-in BYOK (`hybrid_byok`) |
| **Background Worker** | **Celery + Redis** (plus optional `--profile valkey` `BSD-3-Clause` broker alternative) with PostgreSQL authoritative job state |
| **Storage & Database** | PostgreSQL 16 (or SQLite dev) + local private filesystem storage outside the web root (`quarantine/` -> `approved/` immutable lifecycle + HMAC signed export downloads) |

---

## 2. Repository Map

```text
OpsTrail Code/
├── frontend-angular/          # Angular 21 SPA + Vitest + Playwright E2E + Dockerfile
├── apps/
│   └── api/                   # FastAPI modular monolith + LangGraph AI + Celery + Alembic
├── analytics/
│   └── opstrail_analytics/    # Versioned deterministic analytics (Pandera + DuckDB + metrics)
├── contracts/
│   ├── openapi/openapi.json   # Authoritative exported FastAPI OpenAPI schema
│   └── event-schema/          # Canonical event JSON Schema
├── data/samples/              # Synthetic IT incident CSV fixtures only (zero customer data)
├── docs/
│   ├── ai/                    # LangGraph architecture & evaluation plan
│   ├── architecture/          # Baseline, target architecture, API contract & ADRs (ADR-001..014)
│   ├── diagrams/              # Editable SVG architecture & user journey diagrams
│   ├── implementation/        # Phase plan, zero-cost setup, free deployment & config guides
│   ├── licensing/             # THIRD_PARTY_NOTICES.md + license & package inventories
│   └── security/              # AI Threat Model & Data Handling policy
├── docker-compose.yml
└── README.md
```

---

## 3. Windows PowerShell Quick Start (Zero Paid Keys Required)

### Option A: Native Local Development
1. **Run Alembic migrations & start FastAPI API (`apps/api`):**
   ```powershell
   Copy-Item .env.example .env
   Set-Location apps\api
   .\.venv\Scripts\alembic.exe upgrade head
   Set-Location ..\..
   & "apps\api\.venv\Scripts\uvicorn.exe" app.main:app --app-dir apps\api --reload --host 127.0.0.1 --port 8000
   ```
   *(Native development defaults cleanly to SQLite + inline tasks when PostgreSQL/Redis are not running.)*
2. **Start Angular Frontend (`frontend-angular/`, new terminal):**
   ```powershell
   Set-Location frontend-angular
   npm install --legacy-peer-deps
   npm run generate:api
   npm start
   ```
   Open `http://localhost:4200` (API Swagger dev docs: `http://127.0.0.1:8000/docs`, Readiness: `http://127.0.0.1:8000/api/v1/ready`).

3. **Optional Local AI (`qwen3:4b` via Ollama on host):**
   ```powershell
   ollama pull qwen3:4b
   $env:AI_ENABLED = "true"
   $env:FEATURE_AI_ANALYST = "true"
   ```

### Option B: Docker Compose & Optional Profiles
```powershell
Copy-Item .env.example .env
# Core stack (Postgres + Redis + FastAPI + Celery Worker + Angular)
docker compose up --build

# Optional local Ollama container (~2.5 GB manual pull via `ollama pull qwen3:4b`)
docker compose --profile ollama up --build

# Optional BSD-3-Clause Valkey broker alternative or self-hosted Langfuse tracing
docker compose --profile valkey up --build
docker compose --profile langfuse up --build
```

### Option C: Free Cloud Hosting (Vercel + Render + Neon)
- **Full Step-by-Step Guide:** [docs/implementation/FREE_DEPLOYMENT_GUIDE.md](docs/implementation/FREE_DEPLOYMENT_GUIDE.md)
- Frontend deploys to **Vercel** using [`frontend-angular/vercel.json`](frontend-angular/vercel.json) (`OPSTRAIL_API_BASE_URL` pointing to your Render backend).
- Backend deploys cleanly to **Render Free Web Service** using [`render.yaml`](render.yaml) + free PostgreSQL (**Neon** / **Supabase**) and optional BYOK keys (`GROQ_API_KEY`, `OPENROUTER_API_KEY`, `GEMINI_API_KEY`) via `COST_MODE=hybrid_byok`.

### Verification Commands (Windows PowerShell)
```powershell
& "apps\api\.venv\Scripts\ruff.exe" check apps\api analytics
& "apps\api\.venv\Scripts\pytest.exe" analytics\tests -v
& "apps\api\.venv\Scripts\pytest.exe" apps\api\tests -v
Set-Location frontend-angular; npm run generate:api; npm run typecheck; npm run test; npm run build
```

---

## 4. Security, Configuration & Licensing Notes
- **User Inputs & Keys Guide:** See [docs/implementation/USER_INPUTS_AND_CONFIG_GUIDE.md](docs/implementation/USER_INPUTS_AND_CONFIG_GUIDE.md). No paid API keys are required or accepted under `COST_MODE=zero_cost`.
- **Development Auth Guard:** `AUTH_MODE=dev_token` (`Authorization: Bearer local-dev-token`) fails closed if `APP_ENV=production`.
- **Third-Party Licenses & Zero-AGPL Posture:** See [docs/licensing/THIRD_PARTY_NOTICES.md](docs/licensing/THIRD_PARTY_NOTICES.md). `pm4py` (`AGPL-3.0-or-later`) has been removed cleanly; `.xes` parsing runs natively via `defusedxml` (`PSFL`).
