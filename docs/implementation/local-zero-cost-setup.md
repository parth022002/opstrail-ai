# Local Zero-Cost Setup Guide (Windows PowerShell & Docker)

OpsTrail AI executes completely offline after initial package installation and optional model download, with **zero paid cloud subscriptions or API keys**.

---

## 1. Resource Requirements (Local Hardware)
- **Core Analytics Only (`AI_ENABLED=false`, Default):** Python 3.11+, Node.js 22+, ~1 GB RAM, ~1.5 GB disk (dependencies + local SQLite/PostgreSQL data).
- **With Optional Local AI (`AI_ENABLED=true`, Ollama + `qwen3:4b`):** +4–6 GB RAM (or 4 GB+ VRAM) and ~2.5 GB disk for `qwen3:4b` Q4_K_M weights (never auto-downloaded).
- **Optional Self-Hosted Langfuse Profile (`--profile langfuse`):** Additional ~2–4 GB RAM for optional Langfuse container + ClickHouse/Postgres dependencies; completely unnecessary for normal use.

---

## 2. Native Windows PowerShell Quickstart (Zero Cloud Keys)

```powershell
# 1. Backend API setup
cd "apps\api"
.\.venv\Scripts\python.exe -m pip install -e "..\.. \analytics" -e ".[dev]"
alembic upgrade head
$env:COST_MODE = "zero_cost"
$env:AI_ENABLED = "false"
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000

# 2. Frontend Angular setup (new terminal)
cd "frontend-angular"
npm install
npm start   # http://localhost:4200
```

---

## 3. Optional Local AI Setup (Ollama on Windows Host)

1. Install Ollama from `https://ollama.com` (MIT license).
2. Manually pull the verified candidate model (zero network calls occur automatically):
   ```powershell
   ollama pull qwen3:4b
   ```
3. Opt in locally via `.env` (never set cloud keys):
   ```dotenv
   COST_MODE=zero_cost
   ALLOW_PAID_PROVIDERS=false
   ALLOW_CLOUD_LLM=false
   ALLOW_EXTERNAL_TELEMETRY=false
   AI_ENABLED=true
   FEATURE_AI_ANALYST=true
   AI_PROVIDER=ollama
   OLLAMA_BASE_URL=http://localhost:11434/v1
   OLLAMA_MODEL=qwen3:4b
   ```
4. Inside Docker containers talking to Ollama running on the Windows host, set:
   `OLLAMA_BASE_URL=http://host.docker.internal:11434/v1`

---

## 4. Optional Docker Compose Profiles

```powershell
# Core zero-cost stack (Postgres + Redis + FastAPI + Celery Worker + Angular)
docker compose up --build

# Include containerized local Ollama runtime (requires manual model pull inside volume)
docker compose --profile ollama up --build

# Include BSD-3-Clause Valkey broker alternative instead of or alongside Redis
docker compose --profile valkey up --build
```
