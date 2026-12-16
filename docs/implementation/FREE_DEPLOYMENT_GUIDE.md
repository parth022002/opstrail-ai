# Free Cloud Hosting & GitHub Push Guide (Vercel + Render + Neon)

**Developer:** Parth Ahuja *(POC only — not a final production release)*  
**Target Architecture:** Static Angular 21 SPA on **Vercel Free Hobby** + FastAPI Python API on **Render Free Web Service** + Free PostgreSQL (**Neon** / **Supabase**) + Optional BYOK Free-Tier LLMs (**Groq / OpenRouter / Gemini**)

---

## 1. Free-Tier Platform Caveats (Honest Constraints)
- **Render Free Web Service:** Sleeps after 15 minutes of inactivity (~30–60s cold wake), uses an **ephemeral local disk** (`/tmp/opstrail-data` resets on redeploy unless external S3-compatible storage is attached), and runs single-process `JOB_EXECUTION_MODE=inline` because Render Free does not include a separate worker or managed Redis.
- **Neon / Supabase Free PostgreSQL:** Durable metadata, dataset versions, analysis run states, `ai_approval_threads`, improvements, and audit events survive Render restarts cleanly.
- **Showcase Session Auth vs Strict Enterprise OIDC:** [`render.yaml`](../../render.yaml) defaults to `APP_ENV=staging` + `AUTH_MODE=dev_session`, enabling the isolated per-visitor `/api/v1/auth/showcase-session` flow so anyone opening your Vercel URL can try workspaces, uploads, process mining, and AI Copilot immediately without login errors. For locked-down production later, switch to `APP_ENV=production`, `AUTH_MODE=oidc_jwks`, and supply OIDC JWKS/Issuer/Audience.
- **Cloud LLM vs Local Ollama on Render:** Render Free provides 512 MB RAM without GPU, so local 2.5 GB Ollama models cannot run inside the Render container. `render.yaml` enables `COST_MODE=hybrid_byok` (`AI_PROVIDER=groq`, fallback `openrouter,gemini`), while also allowing an HTTPS `OLLAMA_BASE_URL` tunnel if you later self-host Ollama on your own GPU machine.

---

## 2. Step 1 — Clean Secret-Free Push to GitHub (`parth022002/opstrail-ai.git`)

Because this folder currently sits inside a broader parent profile, initialize an isolated repository inside `OpsTrail Code/` and verify `.env` is ignored before pushing:

```powershell
Set-Location "c:\Users\parth\OneDrive\Desktop\OpsTrail - AI Powered Process Intelligence\OpsTrail Code"
git init -b main
git remote add origin https://github.com/parth022002/opstrail-ai.git

# CRITICAL: Verify .env and .local-data are NEVER staged!
git status
git add .
git status   # Confirm .env, *.db, data/private/, node_modules/, .venv/ do NOT appear!
git commit -m "feat: OpsTrail AI Angular + FastAPI POC with zero-cost & BYOK AI"
git push -u origin main
```

---

## 3. Step 2 — Deploy FastAPI Backend on Render (Free Tier)

1. Go to [Render Dashboard](https://dashboard.render.com) → **New +** → **Blueprint** → select `parth022002/opstrail-ai`.
2. Render reads [`render.yaml`](../../render.yaml) automatically. You can also copy/paste from [`.env.render.example`](../../.env.render.example) using Render's **Add from .env** button.
3. Supply these environment variables in the Render Environment tab (**never** put secrets in Git):
   - `DATABASE_URL`: **Pooled** (`-pooler`) PostgreSQL URL from **Neon** (backend automatically switches `postgresql://` -> `postgresql+psycopg://` and disables conflicting PgBouncer prepared statements)
   - `DIRECT_DATABASE_URL`: **Unpooled** (direct) PostgreSQL URL from **Neon** used cleanly by `alembic upgrade head`
   - Optional BYOK free-tier AI keys: `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `GEMINI_API_KEY` (rotated keys; `AI_PROVIDER=groq`, `AI_FALLBACK_ORDER=groq,openrouter,gemini`)
   - *(Optional if hosting your own Ollama GPU server via HTTPS tunnel)*: set `AI_PROVIDER=ollama` and `OLLAMA_BASE_URL=https://<your-ollama-host>/v1`
4. Note your live Render URL, e.g. `https://opstrail-ai-api.onrender.com`, and verify `GET /health` and `GET /api/v1/ready`.

---

## 4. Step 3 — Deploy Angular Frontend on Vercel (Free Hobby)

1. Go to [Vercel Dashboard](https://vercel.com) → **Add New Project** → import `parth022002/opstrail-ai`.
2. Set **Root Directory** to `frontend-angular`.
3. Vercel reads [`frontend-angular/vercel.json`](../../frontend-angular/vercel.json) (`vercel-build` + SPA rewrite).
4. Add Environment Variable in Vercel Project Settings:
   - `OPSTRAIL_API_BASE_URL` = `https://opstrail-ai-api.onrender.com` *(exact Render URL, no trailing slash)*
5. Deploy → open `https://<your-project>.vercel.app`.
