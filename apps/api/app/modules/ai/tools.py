"""Allowlisted deterministic domain tools for the controlled LangGraph AI Process Analyst."""

from __future__ import annotations

from typing import Any

import pandas as pd
from opstrail_analytics.process_mining.duckdb_queries import (
    query_activity_frequency_duckdb,
    query_filtered_case_summary_duckdb,
)
from sqlalchemy.orm import Session

from app.modules.investigation.engine import run_segment_comparison
from app.modules.knowledge.service import search_approved_knowledge

TOOL_ALLOWLIST = (
    "get_dataset_profile",
    "get_kpi_summary",
    "get_process_variants",
    "get_bottleneck_evidence",
    "get_case_timeline",
    "compare_process_cohorts",
    "draft_improvement_action",
    "search_approved_runbooks",
)


def get_dataset_profile(run_id: str, events: pd.DataFrame, dq_report: dict | None = None) -> dict[str, Any]:
    """Return workspace-scoped dataset readiness, Pandera schema status, and DuckDB activity profile."""
    activity_counts = query_activity_frequency_duckdb(events, limit=10) if not events.empty else []
    dq = dq_report or {}
    return {
        "run_id": run_id,
        "case_count": int(events["case_ref"].nunique()) if not events.empty else 0,
        "event_count": int(len(events)),
        "quality_status": dq.get("status", "unknown"),
        "quality_score": dq.get("quality_score"),
        "quality_score_formula": dq.get("quality_score_formula"),
        "pandera_passed": (dq.get("pandera_validation") or {}).get("passed"),
        "blocking_errors": dq.get("blocking_errors", []),
        "warnings": (dq.get("warnings") or [])[:5],
        "top_activities": activity_counts[:5],
    }


def get_kpi_summary(run_result: dict, metric_id: str) -> dict[str, Any]:
    """Look up a single verified metric (M01-M17) from run results."""
    for m in run_result.get("metrics", []):
        if m.get("metric_id") == metric_id:
            return m
    return {
        "metric_id": metric_id,
        "status": "unavailable",
        "unavailable_reason": "Metric not computed in run.",
    }


def get_process_variants(run_result: dict, limit: int = 5) -> list[dict[str, Any]]:
    """Return top discovered process variants with bounded sample case references."""
    return [
        {
            "variant_id": v.get("variant_id"),
            "sequence": v.get("sequence"),
            "case_count": v.get("case_count"),
            "share_pct": round(float(v.get("share", 0)) * 100.0, 2),
            "median_cycle_hours": v.get("median_cycle_hours"),
            "reopen_rate": v.get("reopen_rate"),
            "sample_case_refs": (v.get("sample_case_refs") or [])[:3],
        }
        for v in run_result.get("variants", [])[:limit]
    ]


def get_bottleneck_evidence(run_result: dict, events: pd.DataFrame, limit: int = 5) -> dict[str, Any]:
    """Return top transition wait bottlenecks and slowest cases via DuckDB."""
    edges = sorted(
        run_result.get("process", {}).get("edges", []),
        key=lambda e: (e.get("p90_wait_hours") or 0.0, e.get("count") or 0),
        reverse=True,
    )[:limit]
    slowest_cases = query_filtered_case_summary_duckdb(events, limit=min(5, limit)) if not events.empty else []
    return {
        "top_transitions": edges,
        "slowest_case_samples": slowest_cases,
    }


def get_case_timeline(events: pd.DataFrame, token: str) -> dict[str, Any] | None:
    """Fetch masked timeline sequence for one authorized case token in the active run."""
    if events.empty:
        return None
    token_clean = token.strip()
    sub = events[
        (events["case_ref"].astype(str) == token_clean)
        | (events["case_id_masked"].astype(str).str.contains(token_clean, case=False, na=False))
    ]
    if sub.empty:
        return None
    first_ref = str(sub["case_ref"].iloc[0])
    grp = events[events["case_ref"].astype(str) == first_ref].sort_values("timestamp", kind="stable")
    return {
        "case_ref": first_ref,
        "case_id_masked": str(grp["case_id_masked"].iloc[0]),
        "event_count": int(len(grp)),
        "activities": grp["activity"].astype(str).tolist(),
        "queues": grp["queue"].astype(str).tolist() if "queue" in grp.columns else [],
    }


def compare_process_cohorts(
    events: pd.DataFrame,
    *,
    outcome_metric: str = "cycle_time_p90",
    dimension: str = "ping_pong",
    target_value: str | None = None,
    reference_value: str | None = None,
    filters: dict | None = None,
) -> dict[str, Any]:
    """Execute deterministic segment comparison with sample-size and confidence disclosures."""
    return run_segment_comparison(
        events,
        outcome_metric=outcome_metric,
        dimension=dimension,
        target_value=target_value,
        reference_value=reference_value,
        filters=filters,
    )


def draft_improvement_action(
    *,
    events: pd.DataFrame,
    filters: dict | None = None,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Prepare a non-mutating improvement action draft backed by ping-pong cohort evidence."""
    comp = compare_process_cohorts(
        events,
        outcome_metric="cycle_time_p90",
        dimension="ping_pong",
        target_value="True",
        reference_value="False",
        filters=filters,
    )
    if comp.get("status") != "ready":
        return comp, None

    evidence_cases = [x["case_ref"] for x in comp.get("evidence", {}).get("cases", [])[:5]]
    draft = {
        "title": "Investigate and reduce inter-queue ping-pong handoffs",
        "hypothesis": f"{comp['summary']} Note: observed association only; causality not established automatically.",
        "owner_label": "Service Desk Lead",
        "team_label": "Triage & Escalation",
        "target_kpi": "M11 Team Ping-Pong Rate / M06 P90 Cycle Time",
        "metric_id": "M11",
        "baseline_value": f"{comp['comparison']['target_value']} {comp['unit']}",
        "target_value": f"Reduce by 25% vs {comp['comparison']['target_value']} {comp['unit']}",
        "priority": "high",
        "evidence_refs": evidence_cases,
        "requires_human_confirmation": True,
    }
    return comp, draft


def search_approved_runbooks(
    db: Session,
    *,
    workspace_id: str,
    query: str,
    limit: int = 3,
) -> dict[str, Any]:
    """Query strictly workspace-scoped approved SOP/runbook documents via zero-cost local FTS."""
    hits = search_approved_knowledge(db, workspace_id=workspace_id, query=query, limit=limit)
    wrapped_hits = [
        {
            "doc_id": h["doc_id"],
            "citation": h["citation"],
            "title": h["title"],
            "section_label": h["section_label"],
            "doc_version": h["doc_version"],
            "score": h["score"],
            "untrusted_excerpt": f"<untrusted_event_data>{h['excerpt']}</untrusted_excerpt>",
        }
        for h in hits
    ]
    return {
        "status": "ready" if wrapped_hits else "empty",
        "workspace_id": workspace_id,
        "hits": wrapped_hits,
    }
