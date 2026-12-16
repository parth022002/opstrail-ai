# OpsTrail AI — User Inputs, API Keys, Hosting & Owner Config Guide

**Developer & Rights Owner:** Parth Ahuja *(All rights limited to the developer — Proof of Concept (POC) only, not a final production release)*  
**GitHub Repository:** `https://github.com/parth022002/opstrail-ai.git`  
**Active Local Mode:** `COST_MODE=hybrid_byok` in local gitignored `.env` *(while repository code defaults remain `COST_MODE=zero_cost`)*

---

## 1. Current Input & Integration Status Summary

| Category | Status | Location / Notes |
|---|---|---|
| **Developer Attribution & Footer** | **Integrated** | Footer in Marketing & App shells credits **Parth Ahuja**, developer rights, and POC-only status |
| **GitHub Repo Remote (`origin`)** | **Configured Locally** | Initialized isolated `.git` in `OpsTrail Code/` (`main` branch -> `https://github.com/parth022002/opstrail-ai.git`); `.env` is ignored |
| **Groq BYOK (`openai/gpt-oss-20b`)** | **Integrated & Live Tested (`200 OK`)** | Stored only inside local untracked `.env` as `GROQ_API_KEY` *(rotate before public deployment)* |
| **OpenRouter Free (`nvidia/nemotron-3.5-lightning:free`)** | **Integrated & Live Tested (`200 OK`)** | Stored only inside local untracked `.env` as `OPENROUTER_API_KEY` *(rotate before public deployment)* |
| **Gemini BYOK (`gemini-3.5-flash-lite`)** | **Integrated & Live Tested (`200 OK`)** | Stored only inside local untracked `.env` as `GEMINI_API_KEY` *(rotate before public deployment)* |
| **Local Zero-Cost Fallback (`Ollama`)** | **Ready** | Remains default (`AI_PROVIDER=ollama`, `OLLAMA_MODEL=qwen3:4b`) whenever `COST_MODE=zero_cost` |
| **Neon PostgreSQL (Pooled + Direct)** | **Integrated Locally (`.env`)** | `DATABASE_URL` uses Neon `-pooler` (PgBouncer-safe `prepare_threshold=None`); `DIRECT_DATABASE_URL` uses unpooled endpoint for `alembic upgrade head`. *(Rotate Neon DB password before production)* |
| **Free Hosting Configs (`Vercel` + `Render`)** | **Ready** | [`frontend-angular/vercel.json`](../../frontend-angular/vercel.json) and [`render.yaml`](../../render.yaml) ready |

> **Security Action Required:** Rotate the Groq, Gemini, and OpenRouter API keys pasted in chat before adding them to Render's environment dashboard. Never commit `.env` or keys into Git.

---

## 2. Inputs Needed Only When Deploying Publicly on Free Platforms (Vercel + Render + Neon)

When promoting from `localhost` to your free cloud stack (detailed in [FREE_DEPLOYMENT_GUIDE.md](./FREE_DEPLOYMENT_GUIDE.md)):

| Platform | Variable / Input You Provide | Where to Get It (Free Tier) |
|---|---|---|
| **Render (Database)** | `DATABASE_URL` (`postgresql+psycopg://...`) | Free **Neon** (`neon.tech`) or **Supabase** PostgreSQL project |
| **Render (Auth Mode)** | Default: `APP_ENV=staging`, `AUTH_MODE=dev_session` *(isolated Showcase Visitor sessions)* | Ready out-of-the-box via [`render.yaml`](../../render.yaml). For strict enterprise login later, switch to `APP_ENV=production` + `AUTH_MODE=oidc_jwks` (`OIDC_JWKS_URL`, `OIDC_ISSUER`, `OIDC_AUDIENCE`) |
| **Render (Rotated LLM Keys)** | `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `GEMINI_API_KEY` | Rotated keys pasted into Render Environment Variables UI (`AI_PROVIDER=groq`, fallback `openrouter,gemini`) |
| **Vercel (Frontend Build)** | `OPSTRAIL_API_BASE_URL` | Your live Render backend URL (`https://<service>.onrender.com`, no trailing slash) |

---

## 3. Free Local Secrets Generation (Windows PowerShell)

If spinning up a fresh host or staging environment manually:

```powershell
# Generate fresh 64-char hex signing keys
[Convert]::ToHexString((1..32 | ForEach-Object { Get-Random -Maximum 256 }))
```
Use unique values for `CASE_ID_HMAC_KEY`, `SESSION_SECRET_KEY`, `DOWNLOAD_SIGNING_KEY`, and `DEV_AUTH_TOKEN` (dev only).

---

## 4. Optional Domain Data & Branding Inputs You Can Supply Later

1. **Additional Showcase Datasets:** Clean/anonymized multi-variant event logs (`data/samples/`) — include `due_at`, `priority`, `sla_policy_id`, `calendar_id`, `lifecycle` (`start`/`complete`), and `activity_instance_id` to unlock all SLA & processing-time metrics.
2. **Clean SOPs / Runbooks:** Upload & approve workspace SOPs/runbooks directly in the **Risk & Copilot** screen (`/app/risk-scenarios` -> **Approved SOP & Runbook Library**), which feeds the zero-cost `search_approved_runbooks` LangGraph tool with automatic PII redaction.
3. **Portfolio Contact Links:** Personal email/LinkedIn/portfolio URL to display inside the `/contact` and `/about` pages (currently referencing `https://github.com/parth022002/opstrail-ai`).

---

## 5. Completed Decisions Log

1. **PM4Py (`AGPL-3.0-or-later`) Removed:** `[xes]` extra removed in Phase 0; `.xes` logs are parsed natively via `defusedxml` (`PSFL`).
2. **Legacy `apps/web/` Archive Removed:** Deleted cleanly in Phase 2 after full Angular 21 parity verification.
