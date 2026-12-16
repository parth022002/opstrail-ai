from __future__ import annotations

from datetime import datetime, timezone

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "draft": {"reviewed", "approved", "cancelled", "superseded"},
    "planned": {"reviewed", "approved", "in_progress", "blocked", "completed", "cancelled", "superseded"},
    "approved": {"in_progress", "blocked", "cancelled", "superseded"},
    "in_progress": {"review_due", "blocked", "completed", "cancelled", "superseded"},
    "blocked": {"in_progress", "cancelled", "superseded"},
    "completed": {"review_due", "reviewed", "closed", "reopened", "superseded"},
    "review_due": {"reviewed", "closed", "in_progress", "cancelled", "superseded"},
    "reviewed": {"approved", "closed", "reopened", "superseded"},
    "closed": {"reopened"},
    "cancelled": {"reopened"},
    "superseded": {"reopened"},
    "reopened": {"in_progress", "reviewed", "cancelled"},
}

REQUIRES_REASON_STATUSES = {"cancelled", "reopened", "superseded"}


def validate_status_transition(current_status: str, new_status: str, reason: str | None = None) -> None:
    if new_status == current_status:
        return
    allowed = ALLOWED_TRANSITIONS.get(current_status, set())
    if new_status not in allowed:
        raise ValueError(
            f"Transition '{current_status}' -> '{new_status}' is not allowed. Permitted: {sorted(allowed)}"
        )
    if new_status in REQUIRES_REASON_STATUSES and not (reason and reason.strip()):
        raise ValueError(f"A reason note is required when moving an action to '{new_status}'.")


def build_history_entry(actor_id: str, old_status: str, new_status: str, reason: str | None = None) -> dict:
    return {
        "actor_id": actor_id,
        "from_status": old_status,
        "to_status": new_status,
        "reason": reason or "",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def compute_intervention_comparison(
    *,
    baseline_result: dict,
    followup_result: dict,
    metric_id: str,
) -> tuple[dict, list[str]]:
    """Compare like-for-like metric values and case mix across baseline and follow-up runs."""
    base_metrics = {m["metric_id"]: m for m in baseline_result.get("metrics", [])}
    foll_metrics = {m["metric_id"]: m for m in followup_result.get("metrics", [])}

    bm = base_metrics.get(metric_id)
    fm = foll_metrics.get(metric_id)
    limitations = [
        "Before/after difference is an observational period comparison, not causal proof of intervention impact.",
    ]

    if not bm or not fm or bm.get("value") is None or fm.get("value") is None:
        limitations.append(f"Metric {metric_id} is unavailable in one or both runs; inspect dataset readiness.")
        return {
            "metric_id": metric_id,
            "comparable": False,
            "baseline_value": bm.get("value") if bm else None,
            "followup_value": fm.get("value") if fm else None,
        }, limitations

    b_val = float(bm["value"])
    f_val = float(fm["value"])
    delta = f_val - b_val
    rel_pct = (delta / b_val * 100.0) if b_val != 0 else None

    b_summary = baseline_result.get("summary", {})
    f_summary = followup_result.get("summary", {})
    b_cases = int(b_summary.get("case_count", 0))
    f_cases = int(f_summary.get("case_count", 0))
    if b_cases and abs(f_cases - b_cases) / max(1, b_cases) > 0.25:
        limitations.append(f"Case volume shifted notably ({b_cases} baseline vs {f_cases} follow-up); interpret mix effects cautiously.")

    # Track secondary ping-pong & P90 cycle shifts when available
    secondary_shifts = {}
    for mid in ("M06", "M11", "M13", "M14"):
        if mid in base_metrics and mid in foll_metrics:
            bv = base_metrics[mid].get("value")
            fv = foll_metrics[mid].get("value")
            if bv is not None and fv is not None:
                secondary_shifts[mid] = {
                    "label": base_metrics[mid]["label"],
                    "unit": base_metrics[mid]["unit"],
                    "baseline": bv,
                    "followup": fv,
                    "delta": round(float(fv) - float(bv), 2),
                }

    return {
        "metric_id": metric_id,
        "metric_version": bm.get("metric_version", "1.0.0"),
        "metric_label": bm.get("label", metric_id),
        "unit": bm.get("unit", ""),
        "comparable": True,
        "baseline_value": round(b_val, 2),
        "followup_value": round(f_val, 2),
        "absolute_change": round(delta, 2),
        "relative_change_pct": round(rel_pct, 2) if rel_pct is not None else None,
        "baseline_p90": bm.get("p90"),
        "followup_p90": fm.get("p90"),
        "baseline_cases": b_cases,
        "followup_cases": f_cases,
        "baseline_period": f"{b_summary.get('period_start', '')[:10]}..{b_summary.get('period_end', '')[:10]}",
        "followup_period": f"{f_summary.get('period_start', '')[:10]}..{f_summary.get('period_end', '')[:10]}",
        "secondary_shifts": secondary_shifts,
    }, limitations
