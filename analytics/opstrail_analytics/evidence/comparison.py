from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from opstrail_analytics.metrics.calculator import build_case_summaries
from opstrail_analytics.metrics.dictionary import METRIC_DEFINITIONS, METRIC_VERSION
from opstrail_analytics.process_mining.discovery import apply_filters

OUTCOME_CONFIG = {
    "cycle_time_p90": {
        "metric_id": "M06",
        "label": "P90 Case Cycle Time",
        "unit": "hours",
        "stat": "p90",
        "col": "cycle_hours",
        "population": "completed cases",
    },
    "cycle_time_p50": {
        "metric_id": "M06",
        "label": "Median Case Cycle Time",
        "unit": "hours",
        "stat": "p50",
        "col": "cycle_hours",
        "population": "completed cases",
    },
    "sla_breach_rate": {
        "metric_id": "M14",
        "label": "SLA Breach Rate",
        "unit": "%",
        "stat": "breach_rate",
        "col": "sla_met",
        "population": "matured completed cases with due_at",
    },
    "reopen_rate": {
        "metric_id": "M13",
        "label": "Reopen Rate",
        "unit": "%",
        "stat": "rate",
        "col": "reopened",
        "population": "resolved cases",
    },
    "handoff_count": {
        "metric_id": "M10",
        "label": "Mean Handoffs per Case",
        "unit": "handoffs",
        "stat": "mean",
        "col": "handoff_count",
        "population": "non-cancelled cases",
    },
}

DIMENSION_CONTROLLABILITY = {
    "ping_pong": "high",
    "handoff_band": "high",
    "primary_queue": "high",
    "escalated": "medium",
    "priority": "low",
    "category": "medium",
    "channel": "medium",
    "wait_customer": "low",
}


def _compute_stat(series: pd.Series, stat_type: str) -> float | None:
    clean = series.dropna()
    if len(clean) == 0:
        return None
    if stat_type == "p90":
        return float(clean.quantile(0.90))
    if stat_type == "p50":
        return float(clean.median())
    if stat_type == "mean":
        return float(clean.mean())
    if stat_type == "rate":
        return float(clean.astype(float).mean() * 100.0)
    if stat_type == "breach_rate":
        return float((1.0 - clean.astype(float).mean()) * 100.0)
    return None


def _bootstrap_diff_ci(
    target_vals: pd.Series,
    ref_vals: pd.Series,
    stat_type: str,
    n_boot: int = 300,
) -> tuple[float | None, float | None]:
    t_arr = target_vals.dropna().to_numpy(dtype=float)
    r_arr = ref_vals.dropna().to_numpy(dtype=float)
    if len(t_arr) < 5 or len(r_arr) < 5:
        return None, None
    rng = np.random.default_rng(42)
    diffs = np.empty(n_boot, dtype=float)
    for i in range(n_boot):
        t_s = rng.choice(t_arr, size=len(t_arr), replace=True)
        r_s = rng.choice(r_arr, size=len(r_arr), replace=True)
        if stat_type == "p90":
            diffs[i] = np.percentile(t_s, 90) - np.percentile(r_s, 90)
        elif stat_type == "p50":
            diffs[i] = np.median(t_s) - np.median(r_s)
        elif stat_type == "mean":
            diffs[i] = np.mean(t_s) - np.mean(r_s)
        elif stat_type == "rate":
            diffs[i] = (np.mean(t_s) - np.mean(r_s)) * 100.0
        else:
            diffs[i] = ((1.0 - np.mean(t_s)) - (1.0 - np.mean(r_s))) * 100.0
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return round(float(lo), 2), round(float(hi), 2)


def _eligible_cases(cases: pd.DataFrame, outcome_metric: str) -> pd.DataFrame:
    cfg = OUTCOME_CONFIG[outcome_metric]
    if outcome_metric in {"cycle_time_p90", "cycle_time_p50", "reopen_rate"}:
        sub = cases[cases["case_status"] == "resolved"]
    elif outcome_metric == "sla_breach_rate":
        sub = cases[(cases["case_status"] == "resolved") & (cases["sla_met"].notna())]
    else:
        sub = cases[cases["case_status"] != "cancelled"]
    return sub[sub[cfg["col"]].notna()].copy()


def run_segment_comparison(
    events: pd.DataFrame,
    *,
    outcome_metric: str = "cycle_time_p90",
    dimension: str = "ping_pong",
    target_value: str | None = None,
    reference_value: str | None = None,
    filters: dict[str, Any] | None = None,
    min_n: int = 30,
) -> dict:
    """Compare target vs reference cohorts on an outcome metric with deterministic bootstrap CI and case lineage."""
    if outcome_metric not in OUTCOME_CONFIG:
        raise ValueError(f"Unsupported outcome_metric: {outcome_metric}")
    min_sample = max(1, int(min_n))
    filtered = apply_filters(events, filters)
    cases = build_case_summaries(filtered)
    if cases.empty:
        return {"status": "insufficient_data", "reason": "No cases match active filters."}

    eligible = _eligible_cases(cases, outcome_metric)
    if eligible.empty or dimension not in eligible.columns:
        return {"status": "unsupported", "reason": f"Dimension '{dimension}' or outcome '{outcome_metric}' has no eligible cases."}

    eligible[dimension] = eligible[dimension].astype(str)
    cfg = OUTCOME_CONFIG[outcome_metric]

    if target_value is None:
        counts = eligible[dimension].value_counts()
        candidates = [val for val, cnt in counts.items() if cnt >= 5 and str(val).strip() != ""]
        if len(candidates) < 2:
            return {"status": "insufficient_data", "reason": f"Fewer than 2 populated segments for '{dimension}'."}
        best_val = candidates[0]
        best_score = -1.0
        for val in candidates:
            s_val = _compute_stat(eligible[eligible[dimension] == val][cfg["col"]], cfg["stat"])
            if s_val is not None and s_val > best_score:
                best_score = s_val
                best_val = val
        target_value = str(best_val)

    target_df = eligible[eligible[dimension] == str(target_value)]
    if reference_value and reference_value != "__all_other__":
        ref_df = eligible[eligible[dimension] == str(reference_value)]
        ref_label = str(reference_value)
    else:
        ref_df = eligible[eligible[dimension] != str(target_value)]
        ref_label = f"All other {dimension} segments"

    if target_df.empty or ref_df.empty:
        return {"status": "insufficient_data", "reason": "Target or reference population is empty."}

    t_stat = _compute_stat(target_df[cfg["col"]], cfg["stat"])
    r_stat = _compute_stat(ref_df[cfg["col"]], cfg["stat"])
    if t_stat is None or r_stat is None:
        return {"status": "insufficient_data", "reason": "Outcome statistic could not be computed."}

    abs_diff = t_stat - r_stat
    rel_pct = (abs_diff / r_stat * 100.0) if r_stat != 0 else None
    ci_lo, ci_hi = _bootstrap_diff_ci(target_df[cfg["col"]], ref_df[cfg["col"]], cfg["stat"])

    t_n = len(target_df)
    r_n = len(ref_df)
    low_sample = t_n < min_sample or r_n < min_sample
    prevalence_pct = round((t_n / max(1, len(eligible))) * 100.0, 2)

    if low_sample:
        uncertainty = "high"
    elif ci_lo is not None and ci_hi is not None and (ci_lo * ci_hi) > 0:
        uncertainty = "low"
    else:
        uncertainty = "medium"

    period_start = str(filtered["timestamp"].min().date())
    period_end = str(filtered["timestamp"].max().date())
    metric_def = METRIC_DEFINITIONS[cfg["metric_id"]]

    sorted_target = target_df.sort_values([cfg["col"], "case_ref"], ascending=[False, True], kind="stable")
    sample_refs = sorted_target["case_ref"].head(15).tolist()
    ev_lookup = (
        filtered[filtered["case_ref"].isin(sample_refs)]
        .groupby("case_ref")["event_id"]
        .apply(lambda s: [str(x) for x in s.dropna().head(6) if str(x)])
        .to_dict()
        if "event_id" in filtered.columns
        else {}
    )
    evidence_cases = []
    for row in sorted_target.head(15).itertuples():
        evidence_cases.append(
            {
                "case_ref": row.case_ref,
                "case_id_masked": row.case_id_masked,
                "priority": row.priority,
                "category": row.category,
                "primary_queue": row.primary_queue,
                "cycle_hours": round(row.cycle_hours, 2) if pd.notna(row.cycle_hours) else None,
                "handoff_count": int(row.handoff_count),
                "ping_pong": bool(row.ping_pong),
                "sla_met": None if pd.isna(row.sla_met) else bool(row.sla_met),
                "event_ids": ev_lookup.get(row.case_ref, []),
            }
        )

    direction = "higher" if abs_diff > 0 else ("lower" if abs_diff < 0 else "equal")
    title = f"{dimension}={target_value} associated with {direction} {cfg['label']}"
    summary = (
        f"From {period_start} to {period_end}, {cfg['population']} with {dimension}='{target_value}' (n={t_n}) "
        f"recorded {cfg['label']} of {t_stat:.2f} {cfg['unit']} compared to {r_stat:.2f} {cfg['unit']} "
        f"in {ref_label} (n={r_n}), a difference of {abs_diff:+.2f} {cfg['unit']}"
        + (f" ({rel_pct:+.1f}%)." if rel_pct is not None else ".")
    )

    limitations = [
        "Observational segment comparison; indicates association, not causal proof.",
        f"Eligible population restricted to {cfg['population']} (n_total={len(eligible)}).",
    ]
    if low_sample:
        limitations.append(f"Low sample warning: at least one group has fewer than {min_sample} cases.")

    return {
        "status": "ready",
        "epistemic_type": "computed",
        "output_label": "Computed",
        "title": title,
        "summary": summary,
        "finding_type": "segment_comparison",
        "metric_id": cfg["metric_id"],
        "metric_version": METRIC_VERSION,
        "metric_label": cfg["label"],
        "metric_formula": metric_def["formula"],
        "unit": cfg["unit"],
        "dimension": dimension,
        "target_segment": str(target_value),
        "reference_segment": ref_label,
        "period_start": period_start,
        "period_end": period_end,
        "comparison": {
            "target_n": t_n,
            "reference_n": r_n,
            "target_value": round(t_stat, 2),
            "reference_value": round(r_stat, 2),
            "absolute_diff": round(abs_diff, 2),
            "relative_diff_pct": round(rel_pct, 2) if rel_pct is not None else None,
            "ci_95_low": ci_lo,
            "ci_95_high": ci_hi,
            "low_sample_warning": low_sample,
        },
        "priority_dimensions": {
            "magnitude": round(abs(abs_diff), 2),
            "prevalence_pct": prevalence_pct,
            "uncertainty": uncertainty,
            "controllability": DIMENSION_CONTROLLABILITY.get(dimension, "medium"),
        },
        "evidence": {
            "sample_case_count": len(evidence_cases),
            "cases": evidence_cases,
        },
        "limitations": limitations,
        "suggested_next_check": (
            f"Inspect 3-5 {dimension}='{target_value}' case timelines to verify queue/handoff mechanics before planning an intervention."
        ),
    }


def generate_candidate_investigations(
    events: pd.DataFrame,
    filters: dict[str, Any] | None = None,
    min_n: int = 30,
) -> list[dict]:
    """Scan standard IT incident bottleneck dimensions and return ranked candidate findings."""
    candidates_spec = [
        ("cycle_time_p90", "ping_pong", "True", "False"),
        ("cycle_time_p90", "handoff_band", "2+ handoffs", "0-1 handoffs"),
        ("sla_breach_rate", "ping_pong", "True", "False"),
        ("cycle_time_p90", "primary_queue", None, "__all_other__"),
        ("cycle_time_p90", "wait_customer", "True", "False"),
        ("reopen_rate", "category", None, "__all_other__"),
    ]
    results: list[dict] = []
    for outcome, dim, t_val, r_val in candidates_spec:
        res = run_segment_comparison(
            events,
            outcome_metric=outcome,
            dimension=dim,
            target_value=t_val,
            reference_value=r_val,
            filters=filters,
            min_n=min_n,
        )
        if res.get("status") == "ready" and res["comparison"]["absolute_diff"] > 0:
            results.append(res)
    results.sort(
        key=lambda x: (
            0 if not x["comparison"]["low_sample_warning"] else 1,
            -abs(x["comparison"].get("relative_diff_pct") or 0.0),
        )
    )
    return results
