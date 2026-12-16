from __future__ import annotations

import re
from typing import Any

import pandas as pd
import pandera.pandas as pa

from opstrail_analytics.normalization.canonical import REQUIRED, to_canonical

VALIDATION_VERSION = "1.0.0"
PANDERA_SCHEMA_VERSION = "1.1.0"
QUALITY_SCORE_FORMULA = "max(0, 100 - min(45, rejected_pct * 1.5) - min(25, duplicate_pct * 0.5) - min(20, order_anomaly_pct) - (10 if timezone_unconfirmed else 0))"


def validate_canonical_with_pandera(canonical: pd.DataFrame, *, max_field_length: int = 250) -> dict:
    """Validate normalized canonical event dataframe using Pandera declarative checks."""
    if canonical.empty:
        return {
            "schema_version": PANDERA_SCHEMA_VERSION,
            "passed": False,
            "issue_count": 1,
            "issues": [{"column": "__dataframe__", "check": "non_empty", "failure_case": "0 rows"}],
        }

    columns: dict[str, pa.Column] = {
        "source_row_index": pa.Column(
            int,
            checks=[pa.Check.ge(1)],
            nullable=False,
            coerce=True,
        ),
        "case_ref": pa.Column(
            pa.String,
            checks=[pa.Check.str_length(min_value=8, max_value=64)],
            nullable=False,
            coerce=True,
        ),
        "activity": pa.Column(
            pa.String,
            checks=[pa.Check.str_length(min_value=1, max_value=max_field_length)],
            nullable=False,
            coerce=True,
        ),
        "timestamp": pa.Column(
            checks=[
                pa.Check(lambda s: bool(pd.to_datetime(s, errors="coerce", utc=True).notna().all()), error="valid_utc_timestamp")
            ],
            nullable=False,
        ),
    }
    if "sla_paused_minutes" in canonical.columns:
        columns["sla_paused_minutes"] = pa.Column(
            float,
            checks=[pa.Check.ge(0.0)],
            nullable=True,
            coerce=True,
        )

    schema = pa.DataFrameSchema(columns=columns, coerce=False, strict=False)
    try:
        schema.validate(canonical, lazy=True)
        return {
            "schema_version": PANDERA_SCHEMA_VERSION,
            "passed": True,
            "issue_count": 0,
            "issues": [],
        }
    except pa.errors.SchemaErrors as err:
        failure_cases = err.failure_cases.head(25)
        issues = [
            {
                "column": str(row.get("column", "")),
                "check": str(row.get("check", "")),
                "failure_case": str(row.get("failure_case", ""))[:120],
                "index": None if pd.isna(row.get("index")) else str(row.get("index")),
            }
            for _, row in failure_cases.iterrows()
        ]
        return {
            "schema_version": PANDERA_SCHEMA_VERSION,
            "passed": False,
            "issue_count": len(err.failure_cases),
            "issues": issues,
        }

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}")
SENSITIVE_COL_RE = re.compile(
    r"(email|phone|mobile|ssn|aadhaar|pan|description|narrative|comment|summary|full_name|employee_name|user_name)",
    re.IGNORECASE,
)


def _scan_privacy(frame: pd.DataFrame, mapping: dict) -> list[dict]:
    findings: list[dict] = []
    sample = frame.head(200)
    mapped_sources = {str(v) for v in mapping.values() if isinstance(v, str)}
    for col in frame.columns:
        col_str = str(col)
        col_vals = sample[col].dropna().astype(str)
        has_email = bool(col_vals.str.contains(EMAIL_RE).any()) if not col_vals.empty else False
        has_phone = bool(col_vals.str.contains(PHONE_RE).any()) if not col_vals.empty else False
        is_sensitive_name = bool(SENSITIVE_COL_RE.search(col_str))
        if has_email or has_phone or is_sensitive_name:
            findings.append(
                {
                    "column": col_str,
                    "mapped": col_str in mapped_sources,
                    "signals": [
                        sig
                        for sig, flag in (
                            ("email_pattern", has_email),
                            ("phone_pattern", has_phone),
                            ("sensitive_column_name", is_sensitive_name),
                        )
                        if flag
                    ],
                    "recommendation": (
                        "Pseudonymised automatically if mapped as resource; exclude free-text/PII columns before sharing."
                    ),
                }
            )
    return findings


def _classify_cases(canonical: pd.DataFrame) -> dict[str, int]:
    if canonical.empty:
        return {"completed": 0, "open": 0, "partial": 0, "cancelled": 0, "invalid": 0}

    counts = {"completed": 0, "open": 0, "partial": 0, "cancelled": 0, "invalid": 0}
    has_status = "status" in canonical.columns
    has_outcome = "outcome" in canonical.columns
    has_resolved_col = "resolved_at" in canonical.columns

    case_refs = canonical["case_ref"].astype(str).tolist()
    acts_col = [a.lower() for a in canonical["activity"].astype(str).tolist()]
    statuses_col = [s.lower() for s in canonical["status"].astype(str).tolist()] if has_status else None
    outcomes_col = [o.lower() for o in canonical["outcome"].astype(str).tolist()] if has_outcome else None
    resolved_col = [pd.notna(v) for v in canonical["resolved_at"].tolist()] if has_resolved_col else None

    done_acts = {"resolved", "closed", "solved", "completed", "fixed"}
    start_acts = {"ticket created", "created", "opened", "incident created"}
    cancel_vals = {"cancelled", "canceled"}

    case_info: dict[str, list[Any]] = {}
    for idx, cref in enumerate(case_refs):
        st = case_info.get(cref)
        if st is None:
            # [count, has_cancel, has_done, has_start]
            st = [0, False, False, False]
            case_info[cref] = st
        st[0] += 1
        act = acts_col[idx]
        if act in done_acts:
            st[2] = True
        if act in start_acts:
            st[3] = True
        if resolved_col is not None and resolved_col[idx]:
            st[2] = True
        if statuses_col is not None and statuses_col[idx] in cancel_vals:
            st[1] = True
        if outcomes_col is not None and outcomes_col[idx] in cancel_vals:
            st[1] = True

    for row_cnt, has_cancel, has_done, has_start in case_info.values():
        if has_cancel:
            counts["cancelled"] += 1
        elif has_done:
            counts["completed"] += 1
        elif row_cnt == 1 and not has_start:
            counts["partial"] += 1
        else:
            counts["open"] += 1
    return counts


def _assess_semantic_readiness(canonical: pd.DataFrame, mapping: dict) -> dict[str, dict]:
    if canonical.empty:
        return {}
    cols = set(canonical.columns)
    acts_lower = set(canonical["activity"].astype(str).str.lower())

    has_lifecycle_pairs = False
    if "lifecycle" in cols and "activity_instance_id" in cols:
        lc = canonical["lifecycle"].astype(str).str.lower()
        has_lifecycle_pairs = ("start" in set(lc)) and ("complete" in set(lc))

    has_queue = "queue" in cols and bool((canonical["queue"].astype(str).str.len() > 0).any())
    has_due = "due_at" in cols and bool(canonical["due_at"].notna().any())
    has_created = (
        ("created_at" in cols and bool(canonical["created_at"].notna().any()))
        or any(k in acts_lower for k in ("ticket created", "created", "opened", "incident created"))
    )
    # Require explicit SLA context (priority, policy, calendar, or pause semantics) alongside due_at
    has_sla_context = any(
        col in cols and bool((canonical[col].astype(str).str.len() > 0).any())
        for col in ("priority", "sla_policy_id", "calendar_id")
    ) or ("sla_paused_minutes" in cols)
    has_first_resp = any(k in acts_lower for k in ("first response", "first reply", "acknowledged", "initial triage"))
    has_assigned = any(k in acts_lower for k in ("assigned", "assigned to resolver", "group assigned", "owner set"))
    has_reopen = any("reopen" in a for a in acts_lower)

    return {
        "process_discovery": {"ready": True, "reason": "Required case_id, activity, and timestamp are present."},
        "cycle_time": {"ready": True, "reason": "Ordered case timestamps available; open cases separated."},
        "first_response": {
            "ready": has_created and has_first_resp,
            "reason": "Qualifying creation and first-response activities detected."
            if (has_created and has_first_resp)
            else "Missing explicit First Response / Initial Triage activity.",
        },
        "first_assignment": {
            "ready": has_created and has_assigned,
            "reason": "Assignment activities detected."
            if (has_created and has_assigned)
            else "Missing explicit assignment activity.",
        },
        "activity_processing_time": {
            "ready": has_lifecycle_pairs,
            "reason": "Paired start/complete lifecycle + activity_instance_id detected."
            if has_lifecycle_pairs
            else "Requires paired lifecycle (start/complete) and activity_instance_id.",
        },
        "queue_residence_and_handoffs": {
            "ready": has_queue,
            "reason": "Queue/team transitions present."
            if has_queue
            else "No queue/team field mapped.",
        },
        "reopen_rate": {
            "ready": has_reopen,
            "reason": "Explicit Reopened activity detected."
            if has_reopen
            else "No explicit Reopened activity found in log.",
        },
        "sla_adherence": {
            "ready": has_due and has_created and has_sla_context,
            "reason": "Explicit due_at, creation timestamps, and priority/SLA policy semantics present."
            if (has_due and has_created and has_sla_context)
            else "Requires valid due_at plus priority, SLA policy, calendar, or pause rules; SLA metrics remain disabled.",
        },
    }


def validate_frame(
    frame: pd.DataFrame,
    mapping: dict,
    *,
    hmac_key: str,
    max_field_length: int = 250,
) -> tuple[pd.DataFrame, dict]:
    """Validate mapped event dataframe, emit DQ diagnostics, privacy signals, and normalized frame."""
    missing = [x for x in REQUIRED if not mapping.get(x) or mapping.get(x) not in frame.columns]
    if missing:
        return pd.DataFrame(), {
            "validation_version": VALIDATION_VERSION,
            "status": "needs_correction",
            "blocking_errors": [f"Missing mapping or source column: {x}" for x in missing],
            "warnings": [],
            "source_rows": len(frame),
            "accepted_rows": 0,
            "rejected_rows": len(frame),
            "duplicate_candidates": 0,
            "case_count": 0,
            "activity_count": 0,
            "missingness_pct": {},
            "case_classification": {"completed": 0, "open": 0, "partial": 0, "cancelled": 0, "invalid": 0},
            "semantic_readiness": {},
            "privacy_warnings": _scan_privacy(frame, mapping),
        }

    missingness_pct: dict[str, float] = {}
    for canonical_field, source_col in mapping.items():
        if isinstance(source_col, str) and source_col in frame.columns:
            null_cnt = int(frame[source_col].isna().sum() + (frame[source_col].astype(str).str.strip() == "").sum())
            missingness_pct[canonical_field] = round((null_cnt / max(1, len(frame))) * 100, 2)

    canonical = to_canonical(frame, mapping, hmac_key=hmac_key, max_field_length=max_field_length)
    accepted = len(canonical)
    source = len(frame)
    rejected = max(0, source - accepted)

    accepted_indices = set(canonical["source_row_index"].tolist()) if not canonical.empty else set()
    rejected_samples = []
    if rejected > 0:
        for idx in range(1, min(len(frame) + 1, 5000)):
            if idx not in accepted_indices:
                rejected_samples.append({"source_row_index": idx, "reason": "Missing required field or invalid timestamp"})
                if len(rejected_samples) >= 15:
                    break

    dup_event_id_count = 0
    if mapping.get("event_id") and mapping["event_id"] in frame.columns:
        dup_event_id_count = int(frame[mapping["event_id"]].dropna().duplicated().sum())
    duplicate_candidates = int(
        frame.duplicated(subset=[mapping["case_id"], mapping["activity"], mapping["timestamp"]]).sum()
    )

    timestamp_ties = 0
    order_anomalies = 0
    if not canonical.empty:
        timestamp_ties = int(canonical.duplicated(subset=["case_ref", "timestamp"]).sum())
        if "created_at" in canonical.columns:
            order_anomalies = int(
                (canonical["created_at"].notna() & (canonical["timestamp"] < canonical["created_at"])).sum()
            )

    case_classification = _classify_cases(canonical)
    semantic_readiness = _assess_semantic_readiness(canonical, mapping)
    privacy_warnings = _scan_privacy(frame, mapping)
    pandera_report = validate_canonical_with_pandera(canonical, max_field_length=max_field_length)

    # Cardinality & suspicious timestamp distribution diagnostics
    cardinality = {
        "unique_cases": int(canonical["case_ref"].nunique()) if accepted else 0,
        "unique_activities": int(canonical["activity"].nunique()) if accepted else 0,
        "unique_queues": int(canonical["queue"].nunique()) if accepted and "queue" in canonical.columns else 0,
    }
    suspicious_distributions: list[str] = []
    if accepted > 0:
        top_ts_share = float(canonical["timestamp"].value_counts(normalize=True).iloc[0])
        if accepted >= 20 and top_ts_share > 0.85:
            suspicious_distributions.append(
                f"{round(top_ts_share * 100, 1)}% of events share a single timestamp; verify batch export precision."
            )
        if cardinality["unique_activities"] > 200:
            suspicious_distributions.append(
                f"High activity cardinality ({cardinality['unique_activities']} distinct activities); consider activity alias grouping."
            )
        if "resolved_at" in canonical.columns and "created_at" in canonical.columns:
            neg_res = int(
                (
                    canonical["resolved_at"].notna()
                    & canonical["created_at"].notna()
                    & (canonical["resolved_at"] < canonical["created_at"])
                ).sum()
            )
            if neg_res > 0:
                suspicious_distributions.append(f"{neg_res} rows have resolved_at earlier than created_at.")

    warnings: list[str] = []
    if rejected:
        warnings.append(
            f"{rejected} source rows were excluded because required values were missing or timestamps could not be parsed."
        )
    if dup_event_id_count:
        warnings.append(f"{dup_event_id_count} duplicate source event_id values detected; no silent deduplication applied.")
    elif duplicate_candidates:
        warnings.append(f"{duplicate_candidates} potential duplicate event rows detected; no silent deduplication was applied.")
    if timestamp_ties:
        warnings.append(f"{timestamp_ties} events share identical timestamps within the same case (deterministic tie-breaker used).")
    if order_anomalies:
        warnings.append(f"{order_anomalies} events occur earlier than their mapped created_at timestamp.")
    if not mapping.get("confirm_timezone"):
        warnings.append("Timezone semantics have not been explicitly confirmed.")
    if privacy_warnings:
        warnings.append(f"{len(privacy_warnings)} column(s) triggered advisory privacy/PII warnings.")
    warnings.extend(suspicious_distributions)

    if accepted == 0 or not pandera_report["passed"]:
        status = "not_analysable"
        blocking = ["No valid event rows remain after validation."] if accepted == 0 else [
            f"Pandera schema validation failed ({pandera_report['issue_count']} issue(s))."
        ]
    elif rejected or warnings:
        status = "ready_with_caveats"
        blocking = []
    else:
        status = "ready"
        blocking = []

    date_start = str(canonical["timestamp"].min().isoformat()) if accepted else None
    date_end = str(canonical["timestamp"].max().isoformat()) if accepted else None

    src_denom = max(1, source)
    rejected_pct = (rejected / src_denom) * 100.0
    duplicate_pct = (duplicate_candidates / src_denom) * 100.0
    anomaly_pct = (order_anomalies / src_denom) * 100.0
    tz_penalty = 0.0 if mapping.get("confirm_timezone") else 10.0
    quality_score = round(
        max(0.0, 100.0 - min(45.0, rejected_pct * 1.5) - min(25.0, duplicate_pct * 0.5) - min(20.0, anomaly_pct) - tz_penalty),
        1,
    )
    if blocking:
        quality_score = min(quality_score, 40.0)

    return canonical, {
        "validation_version": VALIDATION_VERSION,
        "status": status,
        "blocking_errors": blocking,
        "warnings": warnings,
        "source_rows": source,
        "accepted_rows": accepted,
        "rejected_rows": rejected,
        "rejected_samples": rejected_samples,
        "duplicate_candidates": duplicate_candidates,
        "duplicate_event_ids": dup_event_id_count,
        "timestamp_ties": timestamp_ties,
        "order_anomalies": order_anomalies,
        "case_count": cardinality["unique_cases"],
        "activity_count": cardinality["unique_activities"],
        "cardinality": cardinality,
        "date_range_start": date_start,
        "date_range_end": date_end,
        "missingness_pct": missingness_pct,
        "case_classification": case_classification,
        "semantic_readiness": semantic_readiness,
        "privacy_warnings": privacy_warnings,
        "pandera_validation": pandera_report,
        "quality_score": quality_score,
        "quality_score_formula": QUALITY_SCORE_FORMULA,
    }
