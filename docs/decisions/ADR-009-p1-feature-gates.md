# ADR-009: P1 AI, Prediction & Simulation Feature Gates & Safety Evaluation

- **Status:** Accepted
- **Date:** 2026-12-13

## Context
Prior starter defaults (`apps/api/app/core/config.py`) drifted by defaulting `FEATURE_DELAY_RISK`, `FEATURE_SCENARIO_SIMULATION`, and `FEATURE_AI_ANALYST` to `True`, violating `.env.example`, PDRD §12, Security v1.0, and Proposal §12.

## Decision
1. **Disabled by Default:** `FEATURE_DELAY_RISK`, `FEATURE_SCENARIO_SIMULATION`, `FEATURE_AI_ANALYST`, and `FEATURE_CONFORMANCE` MUST default to `False` in `apps/api/app/core/config.py` and `.env.example`. Kill switches (`KILL_SWITCH_UPLOADS`, `KILL_SWITCH_EXPORTS`, `KILL_SWITCH_AI`) remain independently enforceable at runtime.
2. **Release Gate Criteria Before Enabling Any P1 Feature:**
   - **Delay-Risk Prediction:** Validated dataset readiness, zero point-in-time feature leakage audit, chronological train/test evaluation, documented model card, explicit `"Predicted"` badge.
   - **Scenario Simulation:** Observed baseline inputs, explicit assumption disclosure, sensitivity range (`min`/`max`), `"Simulated estimate"` badge.
   - **Grounded AI Analyst:** Read-only allow-listed analytics tools only, redacted context (no raw descriptions/emails sent by default), prompt-injection resistance tests, `>= 30`-question known-answer accuracy benchmark passing 100% numeric groundedness, and mandatory human confirmation before any improvement action creation/mutation.
3. **Fail-Closed Enforcement:** Both FastAPI route handlers (`403` when gated) and Angular routes (inspecting `/api/v1/system/gates`) must block/hide P1 capabilities whenever their flags are `False`.

## Consequences
- Corrects the config drift immediately and keeps P0 clean, auditable, and strictly faithful to PDRD/Security baselines.
