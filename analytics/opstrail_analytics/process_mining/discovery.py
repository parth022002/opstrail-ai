from __future__ import annotations

import pandas as pd

from opstrail_analytics.metrics.calculator import (
    build_case_summaries,
    compute_all_metrics,
)


def _sort_events(df: pd.DataFrame) -> pd.DataFrame:
    sort_cols = ["case_ref", "timestamp"]
    if "event_id" in df.columns:
        sort_cols.append("event_id")
    if "source_row_index" in df.columns:
        sort_cols.append("source_row_index")
    return df.sort_values(sort_cols, kind="stable").copy()


def apply_filters(events: pd.DataFrame, filters: dict | None) -> pd.DataFrame:
    if events.empty or not filters:
        return events
    df = events
    if filters.get("date_start"):
        start_ts = pd.to_datetime(filters["date_start"], utc=True, errors="coerce")
        if pd.notna(start_ts):
            df = df[df["timestamp"] >= start_ts]
    if filters.get("date_end"):
        end_ts = pd.to_datetime(filters["date_end"], utc=True, errors="coerce")
        if pd.notna(end_ts):
            df = df[df["timestamp"] <= end_ts]
    for col in ("priority", "category", "queue", "channel"):
        val = filters.get(col)
        if val and col in df.columns:
            matching_cases = df[df[col].astype(str) == str(val)]["case_ref"].unique()
            df = df[df["case_ref"].isin(matching_cases)]
    return df


def discover_process(events: pd.DataFrame, filters: dict | None = None) -> dict:
    """Compute DFG nodes/edges, variants, M01–M17 metrics, and chart series deterministically."""
    filtered = apply_filters(events, filters)
    if filtered.empty:
        return {
            "process": {"nodes": [], "edges": []},
            "variants": [],
            "metrics": [],
            "charts": {"throughput_series": [], "backlog_ageing_series": []},
            "case_summaries": [],
            "filter_options": {},
            "summary": {
                "case_count": 0,
                "event_count": 0,
                "distinct_activities": 0,
                "distinct_transitions": 0,
                "distinct_variants": 0,
                "active_filters": filters or {},
            },
        }

    df = _sort_events(filtered)
    cases_df = build_case_summaries(df)

    if filters:
        if filters.get("case_status"):
            keep_refs = set(cases_df[cases_df["case_status"] == filters["case_status"]]["case_ref"])
            cases_df = cases_df[cases_df["case_ref"].isin(keep_refs)]
            df = df[df["case_ref"].isin(keep_refs)]
        if filters.get("variant"):
            keep_refs = set(cases_df[cases_df["variant"] == filters["variant"]]["case_ref"])
            cases_df = cases_df[cases_df["case_ref"].isin(keep_refs)]
            df = df[df["case_ref"].isin(keep_refs)]

    if df.empty or cases_df.empty:
        return {
            "process": {"nodes": [], "edges": []},
            "variants": [],
            "metrics": [],
            "charts": {"throughput_series": [], "backlog_ageing_series": []},
            "case_summaries": [],
            "filter_options": {},
            "summary": {
                "case_count": 0,
                "event_count": 0,
                "distinct_activities": 0,
                "distinct_transitions": 0,
                "distinct_variants": 0,
                "active_filters": filters or {},
            },
        }

    first_acts = df.groupby("case_ref")["activity"].first().value_counts().to_dict()
    last_acts = df.groupby("case_ref")["activity"].last().value_counts().to_dict()
    node_grp = (
        df.groupby("activity")
        .agg(event_count=("activity", "size"), case_count=("case_ref", "nunique"))
        .reset_index()
        .sort_values(["event_count", "activity"], ascending=[False, True], kind="stable")
    )
    graph_nodes = [
        {
            "id": str(r.activity),
            "label": str(r.activity),
            "event_count": int(r.event_count),
            "case_count": int(r.case_count),
            "start_count": int(first_acts.get(r.activity, 0)),
            "end_count": int(last_acts.get(r.activity, 0)),
        }
        for r in node_grp.itertuples()
    ]

    df["next_activity"] = df.groupby("case_ref")["activity"].shift(-1)
    df["next_ts"] = df.groupby("case_ref")["timestamp"].shift(-1)
    df["wait_hours"] = (df["next_ts"] - df["timestamp"]).dt.total_seconds() / 3600.0
    edges_df = df.dropna(subset=["next_activity"]).copy()
    edge_agg = (
        edges_df.groupby(["activity", "next_activity"])
        .agg(
            count=("next_activity", "size"),
            case_count=("case_ref", "nunique"),
            median_wait_hours=("wait_hours", "median"),
            p90_wait_hours=("wait_hours", lambda s: float(s.quantile(0.90)) if len(s) else 0.0),
        )
        .reset_index()
        .sort_values(["count", "activity", "next_activity"], ascending=[False, True, True], kind="stable")
    )
    graph_edges = [
        {
            "source": str(r.activity),
            "target": str(r.next_activity),
            "count": int(r.count),
            "case_count": int(r.case_count),
            "median_wait_hours": round(float(r.median_wait_hours or 0.0), 2),
            "p90_wait_hours": round(float(r.p90_wait_hours or 0.0), 2),
            "is_loop": str(r.activity) == str(r.next_activity) or "reopen" in str(r.next_activity).lower() or "reopen" in str(r.activity).lower(),
        }
        for r in edge_agg.itertuples()
    ]

    total_cases = max(1, len(cases_df))
    variants: list[dict] = []
    v_groups = cases_df.groupby("variant", sort=False)
    sorted_variants = sorted(v_groups, key=lambda item: (-len(item[1]), str(item[0])))
    for idx, (seq, vdf) in enumerate(sorted_variants[:50], start=1):
        cyc = vdf["cycle_hours"].dropna()
        variants.append(
            {
                "variant_id": f"VAR-{idx:03d}",
                "sequence": str(seq),
                "steps": [s.strip() for s in str(seq).split(" → ") if s.strip()],
                "case_count": len(vdf),
                "share": round(float(len(vdf)) / total_cases, 4),
                "median_cycle_hours": round(float(cyc.median()), 2) if len(cyc) else None,
                "p90_cycle_hours": round(float(cyc.quantile(0.90)), 2) if len(cyc) else None,
                "reopen_rate": round(float(vdf["reopened"].mean()) * 100.0, 2),
                "ping_pong_rate": round(float(vdf["ping_pong"].mean()) * 100.0, 2),
                "sample_case_refs": vdf["case_ref"].head(10).tolist(),
            }
        )

    metrics, charts = compute_all_metrics(df, cases_df)

    case_records = []
    for rec in cases_df.head(400).itertuples():
        case_records.append(
            {
                "case_ref": rec.case_ref,
                "case_id_masked": rec.case_id_masked,
                "case_status": rec.case_status,
                "priority": rec.priority,
                "category": rec.category,
                "primary_queue": rec.primary_queue,
                "cycle_hours": round(rec.cycle_hours, 2) if pd.notna(rec.cycle_hours) else None,
                "handoff_count": int(rec.handoff_count),
                "ping_pong": bool(rec.ping_pong),
                "escalated": bool(rec.escalated),
                "reopened": bool(rec.reopened),
                "sla_met": None if pd.isna(rec.sla_met) else bool(rec.sla_met),
                "event_count": int(rec.event_count),
                "variant": rec.variant,
            }
        )

    filter_options = {
        col: sorted([str(x) for x in df[col].dropna().unique() if str(x).strip()])
        for col in ("priority", "category", "queue", "channel")
        if col in df.columns
    }

    return {
        "process": {"nodes": graph_nodes, "edges": graph_edges},
        "variants": variants,
        "metrics": metrics,
        "charts": charts,
        "case_summaries": case_records,
        "filter_options": filter_options,
        "summary": {
            "case_count": len(cases_df),
            "event_count": len(df),
            "resolved_case_count": int((cases_df["case_status"] == "resolved").sum()),
            "open_case_count": int((cases_df["case_status"] == "open").sum()),
            "cancelled_case_count": int((cases_df["case_status"] == "cancelled").sum()),
            "period_start": str(df["timestamp"].min().isoformat()),
            "period_end": str(df["timestamp"].max().isoformat()),
            "distinct_activities": int(df["activity"].nunique()),
            "distinct_transitions": len(graph_edges),
            "distinct_variants": int(cases_df["variant"].nunique()),
            "active_filters": filters or {},
        },
    }


def build_case_timeline(events: pd.DataFrame, case_ref: str) -> list[dict]:
    """Return deterministically ordered trace events and elapsed wait hours for one case."""
    sub = _sort_events(events[events["case_ref"] == case_ref])
    if sub.empty:
        return []
    sub["prev_ts"] = sub["timestamp"].shift(1)
    timeline: list[dict] = []
    for rec in sub.itertuples():
        wait_h = (
            round(float((rec.timestamp - rec.prev_ts).total_seconds() / 3600.0), 2)
            if pd.notna(rec.prev_ts)
            else 0.0
        )
        timeline.append(
            {
                "source_row_index": int(getattr(rec, "source_row_index", 0)),
                "event_id": str(getattr(rec, "event_id", "")),
                "activity": str(rec.activity),
                "source_activity": str(getattr(rec, "source_activity", rec.activity)),
                "timestamp": rec.timestamp.isoformat(),
                "wait_since_prev_hours": wait_h,
                "queue": str(getattr(rec, "queue", "")),
                "resource": str(getattr(rec, "resource", "")),
                "priority": str(getattr(rec, "priority", "")),
                "status": str(getattr(rec, "status", "")),
            }
        )
    return timeline
