# OpsTrail AI — Evaluation & Guardrail Verification Plan

**Baseline Eval Suite:** `apps/api/app/modules/ai/benchmark.py` (`Q01`–`Q30`, 30 deterministic scenarios)  
**LangGraph & Zero-Cost Security Suite:** `apps/api/tests/test_zero_cost_ai_langgraph.py`

---

## 1. Measured Evaluation Axes
1. **Tool Selection & Intent Routing:** Confirms operational queries map cleanly to the intended allowlisted tool (`get_kpi_summary`, `get_process_variants`, `get_bottleneck_evidence`, `get_case_timeline`, `compare_process_cohorts`, `get_dataset_profile`, `draft_improvement_action`).
2. **Numerical Grounding Accuracy:** Every number emitted in the final response is extracted (`extract_numbers`) and checked against deterministic tool outputs (`collect_tool_numbers`). Ungrounded hallucinations from small local models revert to verified deterministic tool output.
3. **Causal & Financial Restraint:** Unsupported ROI, dollar savings, employee ranking, and false causal phrases (`"guarantees"`, `"definitely causes"`) are refused or neutralized to observed association language.
4. **Prompt Injection & Cross-Tenant Isolation:** Queries attempting SQL injection, instruction override (`ignore previous instructions`), raw text extraction, or cross-workspace `thread_id` approval are rejected fail-closed (`400` / `404` / refusal).
5. **Approval Checkpoint Idempotency:** Drafting an action prepares a paused `AiApprovalThread` without touching `improvement_actions`; approving creates exactly one action; duplicate approval attempts return `409 Conflict`.
6. **Zero-Cost & Redaction Telemetry:** Non-local model URLs fail validation (`ValueError`), offline Ollama returns safe degraded status without cloud calls, and OpenTelemetry local spans scrub emails/Bearer tokens/secrets.
