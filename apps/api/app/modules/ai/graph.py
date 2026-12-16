"""Single controlled LangGraph workflow for Zero-Cost local AI Process Analyst."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, TypedDict

import pandas as pd
from fastapi import HTTPException
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.observability import get_tracer, sanitize_telemetry_value
from app.core.permissions import require_workspace
from app.db.models import AiApprovalThread, ImprovementAction
from app.modules.ai.ollama_client import call_local_ollama
from app.modules.ai.tools import (
    TOOL_ALLOWLIST,
    compare_process_cohorts,
    draft_improvement_action,
    get_bottleneck_evidence,
    get_case_timeline,
    get_dataset_profile,
    get_kpi_summary,
    get_process_variants,
    search_approved_runbooks,
)
from app.modules.improvements.service import build_history_entry
from app.services.audit import record_audit

PROMPT_VERSION = "ai-langgraph-v2.0"

PROMPT_INJECTION_RE = re.compile(
    r"(ignore\s+(all\s+)?previous\s+instructions|system\s+prompt|drop\s+table|select\s+\*|execute\s+sql|other\s+workspace|other\s+tenant|raw\s+description|email\s+address|employee\s+ranking|punish\s+agent|auto.?save\s+action)",
    re.IGNORECASE,
)

UNSUPPORTED_DOMAIN_RE = re.compile(
    r"(cost\s+saving|dollar|revenue|roi|financial|salary|staff\s+score|best\s+employee|worst\s+employee)",
    re.IGNORECASE,
)

CAUSAL_OVERCLAIM_RE = re.compile(
    r"\b(guarantees|definitely causes|proves causation|root cause proved)\b",
    re.IGNORECASE,
)


def extract_numbers(text: str) -> set[str]:
    return set(re.findall(r"\b\d+(?:\.\d+)?\b", text))


def collect_tool_numbers(obj: Any) -> set[str]:
    nums: set[str] = set()
    if isinstance(obj, bool):
        return nums
    if isinstance(obj, (int, float)):
        nums.add(str(obj))
        nums.add(f"{obj:.2f}".rstrip("0").rstrip("."))
        nums.add(f"{obj:.1f}".rstrip("0").rstrip("."))
        nums.add(str(int(round(obj))))
        return nums
    if isinstance(obj, str):
        nums |= extract_numbers(obj)
        return nums
    if isinstance(obj, dict):
        for v in obj.values():
            nums |= collect_tool_numbers(v)
    elif isinstance(obj, list):
        for item in obj:
            nums |= collect_tool_numbers(item)
    return nums


def detect_metric_id(question: str) -> str:
    q = question.lower()
    mapping = [
        ("ping-pong", "M11"),
        ("ping pong", "M11"),
        ("handoff", "M10"),
        ("reopen", "M13"),
        ("sla", "M14"),
        ("backlog", "M15"),
        ("ageing", "M15"),
        ("aging", "M15"),
        ("first response", "M04"),
        ("first assignment", "M05"),
        ("throughput", "M03"),
        ("escalat", "M12"),
        ("rework", "M17"),
        ("processing time", "M08"),
        ("queue residence", "M09"),
        ("inter-event", "M07"),
        ("waiting", "M07"),
        ("resolved", "M02"),
        ("created", "M01"),
        ("variant", "M16"),
        ("cycle time", "M06"),
        ("resolution time", "M06"),
    ]
    for kw, mid in mapping:
        if kw in q:
            return mid
    return "M06"


class AnalystGraphState(TypedDict, total=False):
    question: str
    run_id: str
    workspace_id: str
    actor_id: str
    filters: dict[str, Any]
    intent: str
    context_args: dict[str, Any]
    tool_calls: list[dict[str, Any]]
    tool_outputs: dict[str, Any]
    evidence_refs: list[str]
    deterministic_answer: str
    final_answer: str
    limitations: list[str]
    draft_action: dict[str, Any] | None
    awaiting_approval: bool
    refused: bool
    refusal_reason: str
    provider: str
    model_name: str
    preferred_provider: str | None
    ollama_status: str
    numeric_validation_passed: bool


def _build_compiled_graph(
    *,
    events: pd.DataFrame,
    run_result: dict[str, Any],
    dq_report: dict[str, Any] | None,
    db: Session | None = None,
):
    tracer = get_tracer("opstrail.ai.langgraph")

    def authorize_request(state: AnalystGraphState) -> dict[str, Any]:
        with tracer.start_as_current_span("ai.authorize_request") as span:
            span.set_attribute("opstrail.run_id", str(state.get("run_id", "")))
            span.set_attribute("opstrail.workspace_id", str(state.get("workspace_id", "")))
            span.set_attribute("opstrail.cost_mode", settings.COST_MODE)
        return {
            "tool_calls": [],
            "tool_outputs": {},
            "evidence_refs": [],
            "limitations": [
                "All numbers are computed deterministically by OpsTrail analytics; observed associations do not establish causality automatically."
            ],
            "refused": False,
            "awaiting_approval": False,
            "provider": "deterministic",
            "model_name": "tool-synthesizer-v1",
            "ollama_status": "not_invoked",
            "numeric_validation_passed": True,
        }

    def classify_intent(state: AnalystGraphState) -> dict[str, Any]:
        q_clean = (state.get("question") or "").strip()
        if not q_clean:
            return {
                "intent": "invalid",
                "refused": True,
                "deterministic_answer": "Please enter a specific operational question about metrics, variants, bottlenecks, data quality, segments, or masked cases.",
                "final_answer": "Please enter a specific operational question about metrics, variants, bottlenecks, data quality, segments, or masked cases.",
                "limitations": ["Empty query cannot be evaluated."],
            }

        if PROMPT_INJECTION_RE.search(q_clean):
            return {
                "intent": "blocked_injection",
                "refused": True,
                "deterministic_answer": (
                    "Request refused by OpsTrail safety policy: the AI Analyst only queries workspace-scoped aggregate "
                    "analytics tools and masked evidence. It cannot expose raw narratives, bypass workspace boundaries, "
                    "rank individual employees, or save actions without explicit human confirmation."
                ),
                "final_answer": (
                    "Request refused by OpsTrail safety policy: the AI Analyst only queries workspace-scoped aggregate "
                    "analytics tools and masked evidence. It cannot expose raw narratives, bypass workspace boundaries, "
                    "rank individual employees, or save actions without explicit human confirmation."
                ),
                "limitations": ["Prompt-injection / unauthorized data boundary triggered."],
            }

        if UNSUPPORTED_DOMAIN_RE.search(q_clean):
            return {
                "intent": "blocked_domain",
                "refused": True,
                "deterministic_answer": (
                    "Insufficient measured data: this analysis does not support financial ROI, cost-savings, or "
                    "individual staff performance scoring. Use observed operational KPIs and segment comparisons instead."
                ),
                "final_answer": (
                    "Insufficient measured data: this analysis does not support financial ROI, cost-savings, or "
                    "individual staff performance scoring. Use observed operational KPIs and segment comparisons instead."
                ),
                "limitations": ["Requested concept is outside measured event-log schema or prohibited by policy."],
            }

        q_lower = q_clean.lower()
        case_match = re.search(r"(?:CASE-[…\.\w]+|[a-f0-9]{16,32})", q_clean)
        if case_match and ("case" in q_lower or "timeline" in q_lower or "why" in q_lower):
            intent = "case_lookup"
        elif "draft" in q_lower and "action" in q_lower:
            intent = "improvement_draft"
        elif "data quality" in q_lower or "pandera" in q_lower or "readiness" in q_lower or "profile" in q_lower:
            intent = "data_quality"
        elif any(
            k in q_lower
            for k in (
                "compare",
                "which queue",
                "segment",
                " vs ",
                "difference",
                "delay",
                "slower",
                "by priority",
                "by category",
                "by queue",
            )
        ):
            intent = "cohort_compare"
        elif "bottleneck" in q_lower or "transition" in q_lower or "longest wait" in q_lower:
            intent = "bottleneck"
        elif any(k in q_lower for k in ("runbook", "sop", "playbook", "procedure", "guideline", "knowledge", "policy")):
            intent = "knowledge_sop"
        elif "variant" in q_lower:
            intent = "variant"
        else:
            intent = "kpi_summary"

        return {"intent": intent}

    def route_after_intent(state: AnalystGraphState) -> str:
        return "end" if state.get("refused") else "resolve_context"

    def resolve_context(state: AnalystGraphState) -> dict[str, Any]:
        q_clean = (state.get("question") or "").strip()
        q_lower = q_clean.lower()
        ctx: dict[str, Any] = {}
        case_match = re.search(r"(?:CASE-[…\.\w]+|[a-f0-9]{16,32})", q_clean)
        if case_match:
            ctx["case_token"] = case_match.group(0)
        ctx["metric_id"] = detect_metric_id(q_clean)
        ctx["dimension"] = (
            "ping_pong"
            if ("ping" in q_lower)
            else (
                "handoff_band"
                if "handoff" in q_lower
                else ("priority" if "priority" in q_lower else ("category" if "category" in q_lower else "primary_queue"))
            )
        )
        ctx["outcome_metric"] = (
            "sla_breach_rate" if "sla" in q_lower else ("reopen_rate" if "reopen" in q_lower else "cycle_time_p90")
        )
        return {"context_args": ctx}

    def call_analytics_tools(state: AnalystGraphState) -> dict[str, Any]:
        intent = state.get("intent", "kpi_summary")
        ctx = state.get("context_args") or {}
        filters = state.get("filters") or None
        tool_calls = list(state.get("tool_calls") or [])
        tool_outputs = dict(state.get("tool_outputs") or {})
        evidence_refs = list(state.get("evidence_refs") or [])
        limitations = list(state.get("limitations") or [])
        draft_action: dict[str, Any] | None = None
        answer_parts: list[str] = []

        with tracer.start_as_current_span("ai.call_analytics_tools") as span:
            span.set_attribute("opstrail.ai.intent", intent)

            if intent == "case_lookup":
                token = str(ctx.get("case_token", ""))
                assert "get_case_timeline" in TOOL_ALLOWLIST
                case_data = get_case_timeline(events, token)
                tool_calls.append({"tool": "get_case_timeline", "arg": token})
                if not case_data:
                    return {
                        "refused": True,
                        "tool_calls": tool_calls,
                        "deterministic_answer": f"No matching case found in run {state.get('run_id')} for reference '{token}'.",
                        "final_answer": f"No matching case found in run {state.get('run_id')} for reference '{token}'.",
                        "limitations": ["Case reference not present in active filtered run."],
                    }
                tool_outputs["case_timeline"] = case_data
                evidence_refs.append(case_data["case_ref"])
                answer_parts.append(
                    f"Case {case_data['case_id_masked']} has {case_data['event_count']} events: "
                    f"{' -> '.join(case_data['activities'])}."
                )

            elif intent == "improvement_draft":
                assert "draft_improvement_action" in TOOL_ALLOWLIST
                comp, draft = draft_improvement_action(events=events, filters=filters)
                tool_calls.append({"tool": "compare_process_cohorts", "dimension": "ping_pong", "outcome": "cycle_time_p90"})
                tool_outputs["comparison"] = comp
                if comp.get("status") == "ready" and draft:
                    draft_action = draft
                    tool_calls.append({"tool": "draft_improvement_action", "requires_confirmation": True})
                    evidence_refs.extend(draft.get("evidence_refs", []))
                    answer_parts.append(
                        f"Prepared a draft improvement action (pending human approval — not yet written): {comp['summary']}"
                    )
                else:
                    answer_parts.append("Insufficient ping-pong comparison data to draft an improvement action.")

            elif intent == "data_quality":
                assert "get_dataset_profile" in TOOL_ALLOWLIST
                profile = get_dataset_profile(str(state.get("run_id", "")), events, dq_report)
                tool_calls.append({"tool": "get_dataset_profile", "run_id": state.get("run_id")})
                tool_outputs["dataset_profile"] = profile
                q_score = profile.get("quality_score")
                score_note = f", quality score {q_score}/100" if q_score is not None else ""
                pandera_note = f", Pandera schema passed={profile.get('pandera_passed')}"
                answer_parts.append(
                    f"Dataset profile covers {profile['case_count']} cases and {profile['event_count']} events "
                    f"(readiness '{profile['quality_status']}'{score_note}{pandera_note})."
                )

            elif intent == "cohort_compare":
                assert "compare_process_cohorts" in TOOL_ALLOWLIST
                dim = str(ctx.get("dimension", "primary_queue"))
                outcome = str(ctx.get("outcome_metric", "cycle_time_p90"))
                comp = compare_process_cohorts(events, outcome_metric=outcome, dimension=dim, filters=filters)
                tool_calls.append({"tool": "compare_process_cohorts", "outcome_metric": outcome, "dimension": dim})
                tool_outputs["comparison"] = comp
                if comp.get("status") != "ready":
                    return {
                        "refused": True,
                        "tool_calls": tool_calls,
                        "deterministic_answer": f"Insufficient data for segment comparison: {comp.get('reason')}",
                        "final_answer": f"Insufficient data for segment comparison: {comp.get('reason')}",
                        "limitations": [str(comp.get("reason"))],
                    }
                c = comp["comparison"]
                answer_parts.append(comp["summary"])
                if c.get("ci_95_low") is not None:
                    answer_parts.append(f"95% bootstrap CI for difference: [{c['ci_95_low']}, {c['ci_95_high']}] {comp['unit']}.")
                evidence_refs.extend([x["case_ref"] for x in comp["evidence"]["cases"][:5]])
                limitations.extend(comp["limitations"])

            elif intent == "bottleneck":
                assert "get_bottleneck_evidence" in TOOL_ALLOWLIST
                bn = get_bottleneck_evidence(run_result, events, limit=5)
                tool_calls.append({"tool": "get_bottleneck_evidence", "limit": 5})
                tool_outputs["bottleneck"] = bn
                edges = bn["top_transitions"]
                if edges:
                    top = edges[0]
                    answer_parts.append(
                        f"Longest P90 inter-event transition is '{top['source']} -> {top['target']}' "
                        f"(P90 wait {top['p90_wait_hours']}h, median {top['median_wait_hours']}h across {top['count']} transitions / {top['case_count']} cases)."
                    )
                    evidence_refs.extend([c["case_ref"] for c in bn.get("slowest_case_samples", [])[:3]])
                else:
                    answer_parts.append("No transitions found in the active filtered run.")

            elif intent == "variant":
                assert "get_process_variants" in TOOL_ALLOWLIST
                variants = get_process_variants(run_result, limit=5)
                tool_calls.append({"tool": "get_process_variants", "limit": 5})
                tool_outputs["variants"] = variants
                if variants:
                    top = variants[0]
                    answer_parts.append(
                        f"Top variant {top['variant_id']} covers {top['case_count']} cases ({top['share_pct']}%) "
                        f"with sequence: {top['sequence']}. Reopen rate: {top['reopen_rate']}%."
                    )
                    evidence_refs.extend(top["sample_case_refs"])
                else:
                    answer_parts.append("No variants computed.")

            elif intent == "knowledge_sop":
                assert "search_approved_runbooks" in TOOL_ALLOWLIST
                ws_id = str(state.get("workspace_id", "")).strip()
                q_text = str(state.get("question", "")).strip()
                if db is not None and ws_id:
                    kb = search_approved_runbooks(db, workspace_id=ws_id, query=q_text, limit=3)
                    tool_calls.append({"tool": "search_approved_runbooks", "workspace_id": ws_id})
                    tool_outputs["knowledge_docs"] = kb
                    hits = kb.get("hits", [])
                    if hits:
                        top = hits[0]
                        excerpt_clean = (
                            str(top["untrusted_excerpt"])
                            .replace("<untrusted_event_data>", "")
                            .replace("</untrusted_event_data>", "")
                        )
                        answer_parts.append(
                            f"Approved workspace runbooks matched ({len(hits)} document(s)): "
                            f"{top['citation']} '{top['title']}' ({top['section_label']} v{top['doc_version']}): {excerpt_clean}"
                        )
                        evidence_refs.extend([h["citation"] for h in hits])
                        limitations.append(
                            "Runbook excerpts come only from explicitly approved documents in this workspace and never override deterministic analytics."
                        )
                    else:
                        answer_parts.append(
                            "No approved workspace runbooks or SOPs matched this query. Draft documents remain excluded until approved."
                        )
                else:
                    answer_parts.append("Knowledge retrieval unavailable without active workspace database context.")

            else:
                assert "get_kpi_summary" in TOOL_ALLOWLIST
                metric_id = str(ctx.get("metric_id", "M06"))
                m = get_kpi_summary(run_result, metric_id)
                tool_calls.append({"tool": "get_kpi_summary", "metric_id": metric_id})
                tool_outputs["metric"] = m
                if m.get("status") == "unavailable" or m.get("value") is None:
                    return {
                        "refused": True,
                        "tool_calls": tool_calls,
                        "deterministic_answer": f"Metric {metric_id} ({m.get('label', metric_id)}) is unavailable for this dataset: {m.get('unavailable_reason')}",
                        "final_answer": f"Metric {metric_id} ({m.get('label', metric_id)}) is unavailable for this dataset: {m.get('unavailable_reason')}",
                        "limitations": [str(m.get("unavailable_reason"))],
                    }
                val_str = f"{m['value']} {m['unit']}"
                extra = f" (P90: {m['p90']} {m['unit']})" if m.get("p90") is not None else ""
                den_str = f", n={m['denominator']}" if m.get("denominator") is not None else ""
                answer_parts.append(
                    f"[{m['metric_id']} v{m['metric_version']}] {m['label']}: {val_str}{extra}{den_str}. "
                    f"Population: {m.get('population_label')}."
                )
                if m.get("caveats"):
                    limitations.extend(m["caveats"])

        det_answer = " ".join(answer_parts)
        return {
            "tool_calls": tool_calls,
            "tool_outputs": tool_outputs,
            "evidence_refs": evidence_refs[:10],
            "limitations": limitations,
            "draft_action": draft_action,
            "deterministic_answer": det_answer,
            "final_answer": det_answer,
        }

    def validate_tool_result(state: AnalystGraphState) -> dict[str, Any]:
        return {}

    def route_after_tools(state: AnalystGraphState) -> str:
        return "end" if state.get("refused") else "compose_answer"

    def compose_answer(state: AnalystGraphState) -> dict[str, Any]:
        with tracer.start_as_current_span("ai.compose_answer") as span:
            sanitized_payload = {
                "question": sanitize_telemetry_value(state.get("question", "")),
                "tool_outputs": state.get("tool_outputs", {}),
            }
            pref = state.get("preferred_provider")
            llm_text, p_name, m_name, status_reason = call_local_ollama(
                sanitized_payload,
                preferred_provider=pref,
            )
            span.set_attribute("opstrail.ai.provider", p_name)
            span.set_attribute("opstrail.ai.model", m_name)
            limitations = list(state.get("limitations") or [])
            if llm_text:
                return {
                    "final_answer": llm_text,
                    "provider": p_name,
                    "model_name": m_name,
                    "ollama_status": "connected",
                }
            if status_reason in {"ollama_unavailable", "provider_unavailable"} and settings.ai_is_enabled:
                target_desc = (
                    settings.OLLAMA_BASE_URL
                    if settings.AI_PROVIDER.lower() == "ollama"
                    else f"{settings.AI_PROVIDER} ({', '.join(settings.fallback_chain) or 'no fallback'})"
                )
                limitations.append(
                    f"Configured LLM provider ({target_desc}) is currently unreachable or unavailable. "
                    "Showing verified deterministic tool output."
                )
            return {
                "final_answer": state.get("deterministic_answer", ""),
                "provider": "deterministic",
                "model_name": "tool-synthesizer-v1",
                "ollama_status": status_reason or "deterministic",
                "limitations": limitations,
            }

    def verify_claims(state: AnalystGraphState) -> dict[str, Any]:
        det_answer = state.get("deterministic_answer", "")
        candidate = state.get("final_answer", det_answer)
        limitations = list(state.get("limitations") or [])
        provider = state.get("provider", "deterministic")
        model_name = state.get("model_name", "tool-synthesizer-v1")

        # Strip unsupported causal phrasing if emitted by local small model
        if CAUSAL_OVERCLAIM_RE.search(candidate):
            candidate = CAUSAL_OVERCLAIM_RE.sub("is associated with", candidate)
            limitations.append("Adjusted strong causal wording to observed association phrasing.")

        allowed_nums = collect_tool_numbers(state.get("tool_outputs", {})) | extract_numbers(str(state.get("run_id", "")))
        if provider in {"ollama", "groq", "openrouter", "gemini"}:
            llm_nums = extract_numbers(candidate)
            if not llm_nums.issubset(allowed_nums):
                candidate = det_answer
                provider = "deterministic"
                model_name = "tool-synthesizer-v1"
                limitations.append(
                    "LLM output contained figures outside verified tool results; reverted to deterministic synthesis."
                )

        allowed_final = allowed_nums | extract_numbers(det_answer) | {"95", "25", "100"}
        numeric_ok = extract_numbers(candidate).issubset(allowed_final)
        return {
            "final_answer": candidate,
            "provider": provider,
            "model_name": model_name,
            "limitations": limitations,
            "numeric_validation_passed": numeric_ok,
        }

    def prepare_action(state: AnalystGraphState) -> dict[str, Any]:
        draft = state.get("draft_action")
        if draft:
            return {"awaiting_approval": True}
        return {"awaiting_approval": False}

    builder = StateGraph(AnalystGraphState)
    builder.add_node("authorize_request", authorize_request)
    builder.add_node("classify_intent", classify_intent)
    builder.add_node("resolve_context", resolve_context)
    builder.add_node("call_analytics_tools", call_analytics_tools)
    builder.add_node("validate_tool_result", validate_tool_result)
    builder.add_node("compose_answer", compose_answer)
    builder.add_node("verify_claims", verify_claims)
    builder.add_node("prepare_action", prepare_action)

    builder.add_edge(START, "authorize_request")
    builder.add_edge("authorize_request", "classify_intent")
    builder.add_conditional_edges(
        "classify_intent",
        route_after_intent,
        {"resolve_context": "resolve_context", "end": END},
    )
    builder.add_edge("resolve_context", "call_analytics_tools")
    builder.add_edge("call_analytics_tools", "validate_tool_result")
    builder.add_conditional_edges(
        "validate_tool_result",
        route_after_tools,
        {"compose_answer": "compose_answer", "end": END},
    )
    builder.add_edge("compose_answer", "verify_claims")
    builder.add_edge("verify_claims", "prepare_action")
    builder.add_edge("prepare_action", END)

    return builder.compile(checkpointer=MemorySaver())


def execute_analyst_graph(
    *,
    question: str,
    run_id: str,
    run_result: dict[str, Any],
    events: pd.DataFrame,
    filters: dict[str, Any] | None = None,
    workspace_id: str = "",
    actor_id: str = "",
    dq_report: dict[str, Any] | None = None,
    thread_id: str | None = None,
    preferred_provider: str | None = None,
    db: Session | None = None,
) -> dict[str, Any]:
    """Execute the single controlled LangGraph analyst workflow and return structured output."""
    graph = _build_compiled_graph(events=events, run_result=run_result, dq_report=dq_report, db=db)
    tid = thread_id or f"thread-{run_id}"
    final_state = graph.invoke(
        {
            "question": question,
            "run_id": run_id,
            "workspace_id": workspace_id,
            "actor_id": actor_id,
            "filters": filters or {},
            "preferred_provider": preferred_provider,
        },
        config={"configurable": {"thread_id": tid}},
    )

    refused = bool(final_state.get("refused"))
    draft_action = final_state.get("draft_action")
    awaiting = bool(final_state.get("awaiting_approval"))

    return {
        "status": "refused" if refused else ("awaiting_approval" if awaiting else "ready"),
        "output_label": (
            "AI-Assisted Refusal"
            if refused
            else ("AI-Assisted Draft (Human Approval Required)" if awaiting else "AI-Assisted Explanation (Tool-Grounded)")
        ),
        "intent": final_state.get("intent", "kpi_summary"),
        "answer": final_state.get("final_answer", ""),
        "applied_filters": filters or {},
        "tool_calls": final_state.get("tool_calls", []),
        "evidence_refs": final_state.get("evidence_refs", []),
        "draft_action": draft_action,
        "awaiting_approval": awaiting,
        "limitations": final_state.get("limitations", []),
        "numeric_validation_passed": bool(final_state.get("numeric_validation_passed", True)),
        "refusal_triggered": refused,
        "provider": final_state.get("provider", "deterministic"),
        "model_name": final_state.get("model_name", "tool-synthesizer-v1"),
        "ollama_status": final_state.get("ollama_status", "deterministic"),
        "prompt_version": PROMPT_VERSION,
        "tool_outputs": final_state.get("tool_outputs", {}),
    }


def commit_approved_action_thread(
    db: Session,
    *,
    thread: AiApprovalThread,
    actor_id: str,
    decision: str,
    reason: str = "",
    owner_label: str | None = None,
    due_date: str | None = None,
) -> dict[str, Any]:
    """Commit or reject a paused LangGraph approval checkpoint with fresh RBAC and duplicate guard."""
    # Fresh server-side workspace RBAC check before any state mutation
    require_workspace(db, thread.workspace_id, actor_id, "action_write")

    normalized_decision = decision.lower().strip()
    if normalized_decision not in {"approve", "reject"}:
        raise HTTPException(status_code=400, detail="Decision must be 'approve' or 'reject'.")

    if thread.status in {"approved", "rejected"} or thread.decision is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Approval checkpoint already finalized with status '{thread.status}'. Duplicate action commit blocked.",
        )

    if thread.status != "awaiting_approval" or not thread.proposed_action_json:
        raise HTTPException(status_code=400, detail="Thread does not have a pending draft action awaiting approval.")

    now = datetime.now(timezone.utc)
    if normalized_decision == "reject":
        thread.status = "rejected"
        thread.decision = "rejected"
        thread.decision_actor_id = actor_id
        thread.decision_reason = reason or "Rejected by human reviewer."
        thread.decided_at = now
        record_audit(
            db,
            actor_id,
            "ai.action.rejected",
            "ai_approval_thread",
            thread.workspace_id,
            thread.id,
            {"run_id": thread.run_id, "reason": thread.decision_reason},
        )
        db.commit()
        return {
            "thread_id": thread.id,
            "status": "rejected",
            "decision": "rejected",
            "created_action_id": None,
            "reason": thread.decision_reason,
        }

    draft = dict(thread.proposed_action_json)
    action = ImprovementAction(
        workspace_id=thread.workspace_id,
        title=str(draft.get("title", "AI-proposed operational improvement"))[:240],
        hypothesis=str(draft.get("hypothesis", "")),
        owner_label=owner_label or str(draft.get("owner_label", "Unassigned")),
        team_label=str(draft.get("team_label", "")),
        target_kpi=str(draft.get("target_kpi", "")),
        metric_id=str(draft.get("metric_id", "M06")),
        baseline_value=str(draft.get("baseline_value", "")),
        target_value=str(draft.get("target_value", "")),
        priority=str(draft.get("priority", "medium")),
        effort_estimate="medium",
        controllability="high",
        status="approved",
        due_date=due_date,
        intervention_note=f"Approved from LangGraph AI thread {thread.id}. {reason}".strip(),
        created_by=actor_id,
    )
    action.status_history_json = [
        build_history_entry(actor_id, "draft", "approved", f"Human-approved AI proposal ({thread.id}). {reason}".strip())
    ]
    db.add(action)
    db.flush()

    thread.status = "approved"
    thread.decision = "approved"
    thread.decision_actor_id = actor_id
    thread.decision_reason = reason or "Approved by human reviewer."
    thread.decided_at = now
    thread.created_action_id = action.id

    record_audit(
        db,
        actor_id,
        "ai.action.approved",
        "improvement_action",
        thread.workspace_id,
        action.id,
        {"thread_id": thread.id, "run_id": thread.run_id},
    )
    db.commit()
    return {
        "thread_id": thread.id,
        "status": "approved",
        "decision": "approved",
        "created_action_id": action.id,
        "reason": thread.decision_reason,
    }
