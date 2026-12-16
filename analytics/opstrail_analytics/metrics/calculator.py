"""Pure deterministic KPI calculator implementing M01–M17 and per-case feature summaries."""

from __future__ import annotations

import numpy as np
import pandas as pd

from opstrail_analytics.metrics.dictionary import METRIC_DEFINITIONS, METRIC_VERSION


def _sort_canonical(events: pd.DataFrame) -> pd.DataFrame:
    sort_cols = ["case_ref", "timestamp"]
    if "event_id" in events.columns:
        sort_cols.append("event_id")
    if "source_row_index" in events.columns:
        sort_cols.append("source_row_index")
    return events.sort_values(sort_cols, kind="stable").copy()


def _is_resolved_case(grp: pd.DataFrame) -> bool:
    acts = set(grp["activity"].astype(str).str.lower())
    statuses = set(grp["status"].astype(str).str.lower()) if "status" in grp.columns else set()
    outcomes = set(grp["outcome"].astype(str).str.lower()) if "outcome" in grp.columns else set()
    if "cancelled" in statuses or "cancelled" in outcomes or "canceled" in statuses:
        return False
    if "resolved_at" in grp.columns and grp["resolved_at"].notna().any():
        return True
    return any(k in acts for k in ("resolved", "closed", "solved", "completed", "fixed"))


def _is_cancelled_case(grp: pd.DataFrame) -> bool:
    statuses = set(grp["status"].astype(str).str.lower()) if "status" in grp.columns else set()
    outcomes = set(grp["outcome"].astype(str).str.lower()) if "outcome" in grp.columns else set()
    return bool({"cancelled", "canceled"} & (statuses | outcomes))


def _count_handoffs_and_ping_pong(queues: list[str]) -> tuple[int, bool]:
    cleaned = [q for q in queues if q]
    if len(cleaned) <= 1:
        return 0, False
    collapsed = [cleaned[0]]
    for q in cleaned[1:]:
        if q != collapsed[-1]:
            collapsed.append(q)
    handoffs = max(0, len(collapsed) - 1)
    visited: set[str] = set()
    ping_pong = False
    for q in collapsed:
        if q in visited:
            ping_pong = True
            break
        visited.add(q)
    return handoffs, ping_pong


def build_case_summaries(events: pd.DataFrame) -> pd.DataFrame:
    """Compute deterministic per-case analytical table used by KPIs, variants, and investigations."""
    if events.empty:
        return pd.DataFrame()

    df = _sort_canonical(events)
    reference_end = df["timestamp"].max()

    has_queue = "queue" in df.columns
    has_priority = "priority" in df.columns
    has_category = "category" in df.columns
    has_channel = "channel" in df.columns
    has_due = "due_at" in df.columns
    has_created = "created_at" in df.columns
    has_resolved = "resolved_at" in df.columns
    has_paused = "sla_paused_minutes" in df.columns
    has_sla_context = any(
        col in df.columns and bool((df[col].astype(str).str.len() > 0).any())
        for col in ("priority", "sla_policy_id", "calendar_id")
    ) or has_paused

    records: list[dict] = []
    for case_ref, grp in df.groupby("case_ref", sort=False):
        acts = grp["activity"].astype(str).tolist()
        acts_lower = [a.lower() for a in acts]
        times = grp["timestamp"].tolist()

        created_ts = grp["created_at"].dropna().iloc[0] if (has_created and grp["created_at"].notna().any()) else times[0]
        is_cancelled = _is_cancelled_case(grp)
        is_resolved = _is_resolved_case(grp)

        resolved_ts = None
        if is_resolved:
            if has_resolved and grp["resolved_at"].notna().any():
                resolved_ts = grp["resolved_at"].dropna().iloc[-1]
            else:
                res_matches = [t for a, t in zip(acts_lower, times, strict=False) if a in ("resolved", "solved", "completed", "fixed")]
                resolved_ts = res_matches[-1] if res_matches else times[-1]

        cycle_hours = (
            max(0.0, (resolved_ts - created_ts).total_seconds() / 3600.0)
            if (is_resolved and resolved_ts is not None)
            else None
        )
        age_hours = max(0.0, (reference_end - created_ts).total_seconds() / 3600.0) if (not is_resolved and not is_cancelled) else None

        resp_times = [t for a, t in zip(acts_lower, times, strict=False) if a in ("first response", "first reply", "acknowledged", "initial triage")]
        first_resp_hours = max(0.0, (resp_times[0] - created_ts).total_seconds() / 3600.0) if resp_times else None

        assign_times = [t for a, t in zip(acts_lower, times, strict=False) if a in ("assigned", "assigned to resolver", "group assigned", "owner set")]
        first_assign_hours = max(0.0, (assign_times[0] - created_ts).total_seconds() / 3600.0) if assign_times else None

        queues = grp["queue"].astype(str).tolist() if has_queue else []
        handoffs, ping_pong = _count_handoffs_and_ping_pong(queues)
        primary_queue = next((q for q in queues if q and q != "Service Desk"), queues[0] if queues else "")

        escalated = any("escalat" in a for a in acts_lower)
        reopened = any("reopen" in a for a in acts_lower)
        wait_customer = any("waiting for customer" in a or "pending customer" in a for a in acts_lower)
        work_starts = sum(1 for a in acts_lower if a == "work started")
        rework = reopened or work_starts > 1

        # SLA adherence strictly gated by validated due_at + explicit priority/policy/calendar/pause context
        sla_met = None
        due_ts = grp["due_at"].dropna().iloc[0] if (has_due and grp["due_at"].notna().any()) else None
        paused_min = float(grp["sla_paused_minutes"].max()) if has_paused else 0.0
        if has_sla_context and is_resolved and resolved_ts is not None and due_ts is not None:
            effective_due = due_ts + pd.Timedelta(minutes=paused_min)
            sla_met = bool(resolved_ts <= effective_due)
        open_overdue = bool(has_sla_context and (not is_resolved) and (not is_cancelled) and due_ts is not None and reference_end > due_ts)

        records.append(
            {
                "case_ref": str(case_ref),
                "case_id_masked": str(grp["case_id_masked"].iloc[0]) if "case_id_masked" in grp.columns else str(case_ref)[:10],
                "created_at": created_ts,
                "resolved_at": resolved_ts,
                "case_status": "cancelled" if is_cancelled else ("resolved" if is_resolved else "open"),
                "cycle_hours": cycle_hours,
                "open_age_hours": age_hours,
                "first_response_hours": first_resp_hours,
                "first_assignment_hours": first_assign_hours,
                "handoff_count": handoffs,
                "handoff_band": "2+ handoffs" if handoffs >= 2 else "0-1 handoffs",
                "ping_pong": ping_pong,
                "escalated": escalated,
                "reopened": reopened,
                "wait_customer": wait_customer,
                "rework": rework,
                "sla_met": sla_met,
                "open_overdue": open_overdue,
                "priority": str(grp["priority"].iloc[0]) if has_priority else "",
                "category": str(grp["category"].iloc[0]) if has_category else "",
                "channel": str(grp["channel"].iloc[0]) if has_channel else "",
                "primary_queue": primary_queue,
                "variant": " → ".join(acts),
                "event_count": len(grp),
            }
        )

    return pd.DataFrame(records)


def _metric_entry(
    metric_id: str,
    *,
    value: float | None,
    p50: float | None = None,
    p90: float | None = None,
    numerator: int | None = None,
    denominator: int | None = None,
    population_label: str = "",
    status: str | None = None,
    unavailable_reason: str | None = None,
    caveats: list[str] | None = None,
) -> dict:
    defn = METRIC_DEFINITIONS[metric_id]
    epistemic_type = defn.get("epistemic_type", "computed")
    resolved_status = status or "observed"
    output_label = (
        "Unavailable"
        if resolved_status == "unavailable"
        else ("Observed" if epistemic_type == "observed" else "Computed")
    )
    return {
        "metric_id": metric_id,
        "metric_version": METRIC_VERSION,
        "label": defn["label"],
        "formula": defn["formula"],
        "unit": defn["unit"],
        "period_basis": defn["period_basis"],
        "epistemic_type": epistemic_type,
        "output_label": output_label,
        "value": value,
        "p50": p50,
        "p90": p90,
        "numerator": numerator,
        "denominator": denominator,
        "population_label": population_label,
        "status": resolved_status,
        "unavailable_reason": unavailable_reason,
        "caveats": caveats or [],
    }


def _compute_activity_processing_hours(events: pd.DataFrame) -> list[float]:
    if not {"lifecycle", "activity_instance_id"}.issubset(events.columns):
        return []
    sub = events[(events["activity_instance_id"].astype(str).str.len() > 0) & (events["lifecycle"].astype(str).str.len() > 0)]
    if sub.empty:
        return []
    durations: list[float] = []
    for (_, _), grp in sub.groupby(["case_ref", "activity_instance_id"], sort=False):
        lc = grp["lifecycle"].astype(str).str.lower()
        starts = grp[lc == "start"]["timestamp"]
        completes = grp[lc == "complete"]["timestamp"]
        if not starts.empty and not completes.empty:
            delta = (completes.max() - starts.min()).total_seconds() / 3600.0
            if delta >= 0:
                durations.append(float(delta))
    return durations


def _compute_queue_residence_hours(events: pd.DataFrame) -> list[float]:
    if "queue" not in events.columns:
        return []
    sub = _sort_canonical(events[events["queue"].astype(str).str.len() > 0])
    if sub.empty:
        return []
    durations: list[float] = []
    for _, grp in sub.groupby("case_ref", sort=False):
        queues = grp["queue"].astype(str).tolist()
        times = grp["timestamp"].tolist()
        spell_start = times[0]
        curr_q = queues[0]
        for q, t in zip(queues[1:], times[1:], strict=False):
            if q != curr_q:
                durations.append(max(0.0, (t - spell_start).total_seconds() / 3600.0))
                spell_start = t
                curr_q = q
        if times[-1] > spell_start:
            durations.append(max(0.0, (times[-1] - spell_start).total_seconds() / 3600.0))
    return durations


def compute_all_metrics(events: pd.DataFrame, cases: pd.DataFrame) -> tuple[list[dict], dict]:
    """Compute M01–M17 governed metrics plus chart series (throughput & backlog ageing)."""
    if events.empty or cases.empty:
        return [], {"throughput_series": [], "backlog_ageing_series": []}

    total_cases = len(cases)
    resolved_df = cases[cases["case_status"] == "resolved"]
    open_df = cases[cases["case_status"] == "open"]
    cancelled_cnt = int((cases["case_status"] == "cancelled").sum())
    eligible_non_cancelled = cases[cases["case_status"] != "cancelled"]

    t_min = events["timestamp"].min()
    t_max = events["timestamp"].max()
    weeks = max(1.0, (t_max - t_min).total_seconds() / (7 * 86400.0))

    metrics: list[dict] = []

    metrics.append(
        _metric_entry(
            "M01",
            value=total_cases,
            numerator=total_cases,
            denominator=None,
            population_label=f"All {total_cases} distinct cases ({cancelled_cnt} cancelled)",
        )
    )
    metrics.append(
        _metric_entry(
            "M02",
            value=len(resolved_df),
            numerator=len(resolved_df),
            denominator=total_cases,
            population_label=f"Resolved cases ({len(open_df)} still open excluded)",
        )
    )
    metrics.append(
        _metric_entry(
            "M03",
            value=round(len(resolved_df) / weeks, 2),
            numerator=len(resolved_df),
            denominator=round(weeks, 1),
            population_label=f"Resolved cases across {weeks:.1f} weeks",
        )
    )

    fr = cases["first_response_hours"].dropna()
    if len(fr) > 0:
        metrics.append(
            _metric_entry(
                "M04",
                value=round(float(fr.median()), 2),
                p50=round(float(fr.median()), 2),
                p90=round(float(fr.quantile(0.90)), 2),
                denominator=len(fr),
                population_label=f"{len(fr)} cases with first response event",
            )
        )
    else:
        metrics.append(
            _metric_entry("M04", value=None, status="unavailable", unavailable_reason="No qualifying First Response / Initial Triage events detected.")
        )

    fa = cases["first_assignment_hours"].dropna()
    if len(fa) > 0:
        metrics.append(
            _metric_entry(
                "M05",
                value=round(float(fa.median()), 2),
                p50=round(float(fa.median()), 2),
                p90=round(float(fa.quantile(0.90)), 2),
                denominator=len(fa),
                population_label=f"{len(fa)} cases with assignment event",
            )
        )
    else:
        metrics.append(
            _metric_entry("M05", value=None, status="unavailable", unavailable_reason="No explicit assignment events detected.")
        )

    cyc = resolved_df["cycle_hours"].dropna()
    if len(cyc) > 0:
        metrics.append(
            _metric_entry(
                "M06",
                value=round(float(cyc.median()), 2),
                p50=round(float(cyc.median()), 2),
                p90=round(float(cyc.quantile(0.90)), 2),
                denominator=len(cyc),
                population_label=f"{len(cyc)} completed cases ({len(open_df)} open excluded)",
                caveats=["Open cases are reported separately in M15 to prevent right-censoring bias."],
            )
        )
    else:
        metrics.append(_metric_entry("M06", value=None, status="unavailable", unavailable_reason="No completed cases available."))

    ev_sorted = _sort_canonical(events)
    ev_sorted["prev_ts"] = ev_sorted.groupby("case_ref")["timestamp"].shift(1)
    waits = ((ev_sorted["timestamp"] - ev_sorted["prev_ts"]).dt.total_seconds() / 3600.0).dropna()
    waits = waits[waits >= 0]
    metrics.append(
        _metric_entry(
            "M07",
            value=round(float(waits.median()), 2) if len(waits) else 0.0,
            p50=round(float(waits.median()), 2) if len(waits) else 0.0,
            p90=round(float(waits.quantile(0.90)), 2) if len(waits) else 0.0,
            denominator=len(waits),
            population_label=f"{len(waits)} consecutive event transitions",
            caveats=["Inter-event waiting is raw elapsed gap, not automatically active queue wait."],
        )
    )

    proc_hrs = _compute_activity_processing_hours(events)
    if proc_hrs:
        arr = np.array(proc_hrs, dtype=float)
        metrics.append(
            _metric_entry(
                "M08",
                value=round(float(np.median(arr)), 2),
                p50=round(float(np.median(arr)), 2),
                p90=round(float(np.percentile(arr, 90)), 2),
                denominator=len(proc_hrs),
                population_label=f"{len(proc_hrs)} paired lifecycle instances",
            )
        )
    else:
        metrics.append(
            _metric_entry(
                "M08",
                value=None,
                status="unavailable",
                unavailable_reason="Requires paired lifecycle (start/complete) and activity_instance_id.",
            )
        )

    q_res = _compute_queue_residence_hours(events)
    if q_res:
        q_arr = np.array(q_res, dtype=float)
        metrics.append(
            _metric_entry(
                "M09",
                value=round(float(np.median(q_arr)), 2),
                p50=round(float(np.median(q_arr)), 2),
                p90=round(float(np.percentile(q_arr, 90)), 2),
                denominator=len(q_res),
                population_label=f"{len(q_res)} observed queue spells",
            )
        )
    else:
        metrics.append(_metric_entry("M09", value=None, status="unavailable", unavailable_reason="No queue/team field mapped."))

    has_queue = "queue" in events.columns and bool((events["queue"].astype(str).str.len() > 0).any())
    if has_queue and len(eligible_non_cancelled) > 0:
        h_series = eligible_non_cancelled["handoff_count"]
        pp_num = int(eligible_non_cancelled["ping_pong"].sum())
        pp_den = len(eligible_non_cancelled)
        metrics.append(
            _metric_entry(
                "M10",
                value=round(float(h_series.mean()), 2),
                p50=round(float(h_series.median()), 2),
                p90=round(float(h_series.quantile(0.90)), 2),
                denominator=pp_den,
                population_label=f"{pp_den} non-cancelled cases",
            )
        )
        metrics.append(
            _metric_entry(
                "M11",
                value=round((pp_num / max(1, pp_den)) * 100.0, 2),
                numerator=pp_num,
                denominator=pp_den,
                population_label=f"{pp_num} of {pp_den} cases returned to a prior queue",
                caveats=["Observed loop frequency; not automatically waste without timeline inspection."],
            )
        )
    else:
        metrics.append(_metric_entry("M10", value=None, status="unavailable", unavailable_reason="No queue/team transitions available."))
        metrics.append(_metric_entry("M11", value=None, status="unavailable", unavailable_reason="No queue/team transitions available."))

    esc_num = int(eligible_non_cancelled["escalated"].sum())
    esc_den = max(1, len(eligible_non_cancelled))
    metrics.append(
        _metric_entry(
            "M12",
            value=round((esc_num / esc_den) * 100.0, 2),
            numerator=esc_num,
            denominator=esc_den,
            population_label=f"{esc_num} of {esc_den} cases with explicit Escalated event",
        )
    )

    if len(resolved_df) > 0:
        re_num = int(resolved_df["reopened"].sum())
        re_den = len(resolved_df)
        metrics.append(
            _metric_entry(
                "M13",
                value=round((re_num / re_den) * 100.0, 2),
                numerator=re_num,
                denominator=re_den,
                population_label=f"{re_num} of {re_den} resolved cases reopened",
            )
        )
    else:
        metrics.append(_metric_entry("M13", value=None, status="unavailable", unavailable_reason="No resolved cases in scope."))

    sla_valid = resolved_df[resolved_df["sla_met"].notna()]
    if len(sla_valid) > 0:
        met_num = int(sla_valid["sla_met"].sum())
        met_den = len(sla_valid)
        overdue_open = int(open_df["open_overdue"].sum()) if not open_df.empty else 0
        metrics.append(
            _metric_entry(
                "M14",
                value=round((met_num / met_den) * 100.0, 2),
                numerator=met_num,
                denominator=met_den,
                population_label=f"{met_num}/{met_den} matured completed cases ({overdue_open} open overdue separate)",
                caveats=[f"{overdue_open} open cases are currently past due_at (tracked separately)."],
            )
        )
    else:
        metrics.append(
            _metric_entry(
                "M14",
                value=None,
                status="unavailable",
                unavailable_reason="Requires valid due_at plus priority, SLA policy, calendar, or pause semantics on completed cases.",
            )
        )

    if len(open_df) > 0:
        ages = open_df["open_age_hours"].dropna()
        metrics.append(
            _metric_entry(
                "M15",
                value=round(float(ages.median()), 2),
                p50=round(float(ages.median()), 2),
                p90=round(float(ages.quantile(0.90)), 2),
                numerator=len(open_df),
                denominator=total_cases,
                population_label=f"{len(open_df)} open cases at {t_max.strftime('%Y-%m-%d')}",
            )
        )
    else:
        metrics.append(
            _metric_entry(
                "M15",
                value=0.0,
                p50=0.0,
                p90=0.0,
                numerator=0,
                denominator=total_cases,
                population_label="0 open cases at period end",
            )
        )

    top_var_count = int(cases["variant"].value_counts().iloc[0]) if not cases.empty else 0
    metrics.append(
        _metric_entry(
            "M16",
            value=round((top_var_count / total_cases) * 100.0, 2),
            numerator=top_var_count,
            denominator=total_cases,
            population_label=f"{top_var_count} of {total_cases} cases follow dominant variant",
        )
    )
    rw_num = int(eligible_non_cancelled["rework"].sum())
    metrics.append(
        _metric_entry(
            "M17",
            value=round((rw_num / max(1, len(eligible_non_cancelled))) * 100.0, 2),
            numerator=rw_num,
            denominator=len(eligible_non_cancelled),
            population_label=f"{rw_num} cases with repeated execution or reopen",
        )
    )

    throughput_series: list[dict] = []
    if not resolved_df.empty and resolved_df["resolved_at"].notna().any():
        r_copy = resolved_df.dropna(subset=["resolved_at"]).copy()
        r_copy["week"] = r_copy["resolved_at"].dt.tz_convert(None).dt.to_period("W").dt.start_time.dt.strftime("%Y-%m-%d")
        wk = r_copy.groupby("week").size().reset_index(name="resolved_cases").sort_values("week")
        throughput_series = wk.to_dict(orient="records")

    age_bands = [("<4h", 0, 4), ("4-24h", 4, 24), ("1-3d", 24, 72), ("3-7d", 72, 168), (">7d", 168, 10_000_000)]
    backlog_series: list[dict] = []
    if not open_df.empty:
        ages = open_df["open_age_hours"].dropna()
        for label, lo, hi in age_bands:
            backlog_series.append({"band": label, "open_cases": int(((ages >= lo) & (ages < hi)).sum())})
    else:
        backlog_series = [{"band": label, "open_cases": 0} for label, _, _ in age_bands]

    return metrics, {"throughput_series": throughput_series, "backlog_ageing_series": backlog_series}
