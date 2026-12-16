# ADR-014: Hybrid BYOK LLM Routing (Groq, OpenRouter, Gemini) & Free Hosting Blueprints

**Status:** Accepted  
**Date:** 2026-12-16  
**Supersedes / Extends:** `ADR-010` (preserves strict `zero_cost` repository default while adding explicit `hybrid_byok` opt-in)

## Decision
1. Keep repository defaults strictly **`COST_MODE=zero_cost`**, `ALLOW_CLOUD_LLM=false`, `ALLOW_PAID_PROVIDERS=false`, `AI_PROVIDER=ollama`, and `AI_ENABLED=false` with zero API keys in `.env.example`, source, or bundles.
2. Add an explicit opt-in mode **`COST_MODE=hybrid_byok`** + `ALLOW_CLOUD_LLM=true` inside `apps/api/app/core/config.py` and `apps/api/app/modules/ai/ollama_client.py` supporting developer BYOK free-tier endpoints over HTTPS allowlisted hosts (`api.groq.com`, `openrouter.ai`, `generativelanguage.googleapis.com`) using `httpx` REST (no paid-SDK vendor lock-in).
3. Enforce zero silent fallback from `zero_cost` Ollama to external APIs, redact API keys (`gsk_`, `sk-or-v1-`, `AIza`, `AQ.`, `x-goog-api-key`) in logs & OpenTelemetry spans, and retain numeric claim + causal wording checks on all provider outputs.
4. Provide zero-subscription deployment blueprints for **Vercel** (`frontend-angular/vercel.json`) and **Render + Neon Free Postgres** (`render.yaml`).
