# ADR-010: Zero-Cost Cost Guard and Local-Only Ollama Runtime

**Status:** Accepted  
**Date:** 2026-12-14  
**Context:** Baseline configuration carried `google-genai` and OpenAI defaults (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `OPENAI_BASE_URL=https://api.openai.com/v1`), creating accidental billing/cloud-egress risk. Zero-Cost Enhancement Spec v1.0 mandates zero recurring paid APIs, no silent cloud fallback, and offline capability after setup.

## Decision
1. Remove `google-genai` and `google-auth` from `apps/api/pyproject.toml` and `.venv`.
2. Introduce explicit **Cost Guard** configuration in `apps/api/app/core/config.py`:
   - `COST_MODE="zero_cost"` (default)
   - `ALLOW_PAID_PROVIDERS=False`
   - `ALLOW_CLOUD_LLM=False`
   - `ALLOW_EXTERNAL_TELEMETRY=False`
   - `AI_ENABLED=False` (synchronized with `FEATURE_AI_ANALYST`)
   - `AI_PROVIDER="ollama"`
   - `OLLAMA_BASE_URL="http://localhost:11434/v1"` (native default; `http://host.docker.internal:11434/v1` in Docker override)
   - `OLLAMA_MODEL="qwen3:4b"`
   - `OLLAMA_TIMEOUT_SECONDS=90`
3. Enforce a fail-closed host/provider validator: when `COST_MODE == "zero_cost"`, `ALLOW_CLOUD_LLM` and `ALLOW_PAID_PROVIDERS` cannot enable external SaaS hosts (`api.openai.com`, `generativelanguage.googleapis.com`, etc.), and `OLLAMA_BASE_URL` accepts only loopback/Docker host gateways (`localhost`, `127.0.0.1`, `::1`, `host.docker.internal`, Docker service `ollama`).
4. Never fall back to deterministic/fabricated AI prose silently when Ollama is selected or unavailable unless explicit unavailable status is surfaced to the user, and keep all core deterministic analytics functional with `AI_ENABLED=False`.

## Consequences
- Zero API key required to configure, test, or run OpsTrail AI locally.
- Users wanting local LLM synthesis manually install Ollama and run `ollama pull qwen3:4b`.
- Cloud LLM endpoints are blocked both at configuration validation time and adapter request time.
