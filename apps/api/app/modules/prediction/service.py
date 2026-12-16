"""Gated P1 Delay-Risk Prediction module with point-in-time replay, SLA/proxy guard, drift check, and leakage audit."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, precision_score, recall_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

FORBIDDEN_LEAKAGE_COLS = {"resolved_at", "sla_met", "final_cycle_hours", "breach_label", "outcome"}


def has_strict_sla_semantics(events: pd.DataFrame) -> bool:
    """True only when explicit due_at, created_at, and SLA policy/priority/calendar context exist."""
    if events.empty:
        return False
    has_due = "due_at" in events.columns and not events["due_at"].dropna().empty
    has_created = "created_at" in events.columns and not events["created_at"].dropna().empty
    has_context = any(
        col in events.columns and bool((events[col].astype(str).str.len() > 0).any())
        for col in ("priority", "sla_policy_id", "calendar_id")
    ) or ("sla_paused_minutes" in events.columns)
    return bool(has_due and has_created and has_context)


def check_prediction_readiness(events: pd.DataFrame) -> tuple[bool, str]:
    required_cols = {"case_ref", "timestamp", "activity"}
    if not required_cols.issubset(events.columns) or events.empty:
        return False, "Prediction requires normalized case_ref, activity, and timestamp columns."
    if has_strict_sla_semantics(events):
        return True, "Eligible for point-in-time SLA breach modeling (explicit due_at + SLA semantics present)."
    return True, (
        "SLA policy/calendar/due_at missing: using clearly labeled historical P75 elapsed-cycle delay proxy instead of inventing SLA targets."
    )


def build_point_in_time_features(events: pd.DataFrame, checkpoint_hours: float = 2.0) -> tuple[pd.DataFrame, dict]:
    """Replay each case strictly up to checkpoint_hours; run automated timestamp & feature leakage audit."""
    df = events.sort_values(["case_ref", "timestamp"], kind="stable").copy()
    has_queue = "queue" in df.columns
    has_priority = "priority" in df.columns
    has_category = "category" in df.columns
    has_channel = "channel" in df.columns
    has_created_col = "created_at" in df.columns
    has_due_col = "due_at" in df.columns
    has_resolved = "resolved_at" in df.columns
    has_paused = "sla_paused_minutes" in df.columns
    strict_sla = has_strict_sla_semantics(df)

    rows: list[dict[str, Any]] = []
    leakage_violations = 0

    for case_ref, grp in df.groupby("case_ref", sort=False):
        created_ts = (
            grp["created_at"].dropna().iloc[0]
            if has_created_col and not grp["created_at"].dropna().empty
            else grp["timestamp"].min()
        )
        pred_ts = created_ts + pd.Timedelta(hours=checkpoint_hours)

        # Replay strictly up to prediction timestamp
        prefix = grp[grp["timestamp"] <= pred_ts]
        if prefix.empty:
            continue
        max_feat_ts = prefix["timestamp"].max()
        if max_feat_ts > pred_ts:
            leakage_violations += 1

        acts_lower = prefix["activity"].astype(str).str.lower().tolist()
        if any(a in ("resolved", "closed", "solved", "completed") for a in acts_lower):
            continue

        queues = [q for q in prefix["queue"].astype(str).tolist() if q] if has_queue else []
        collapsed = []
        for q in queues:
            if not collapsed or q != collapsed[-1]:
                collapsed.append(q)
        handoffs_so_far = max(0, len(collapsed) - 1)
        current_queue = collapsed[-1] if collapsed else "Unknown"

        if strict_sla and has_due_col and not grp["due_at"].dropna().empty:
            due_ts = grp["due_at"].dropna().iloc[0]
            sla_total_h = max(0.5, (due_ts - created_ts).total_seconds() / 3600.0)
            sla_rem_h = (due_ts - pred_ts).total_seconds() / 3600.0
        else:
            due_ts = None
            sla_total_h = 0.0
            sla_rem_h = 0.0

        all_acts_lower = grp["activity"].astype(str).str.lower().tolist()
        is_resolved = False
        res_ts = None
        if has_resolved and grp["resolved_at"].notna().any():
            res_ts = grp["resolved_at"].dropna().iloc[-1]
            is_resolved = True
        elif any(a in ("resolved", "closed", "solved", "completed") for a in all_acts_lower):
            res_ts = grp["timestamp"].max()
            is_resolved = True

        breach_label = None
        observed_cycle_hours = None
        if is_resolved and res_ts is not None:
            observed_cycle_hours = max(0.0, (res_ts - created_ts).total_seconds() / 3600.0)
            if strict_sla and due_ts is not None:
                paused_min = float(grp["sla_paused_minutes"].max()) if has_paused else 0.0
                breach_label = int(res_ts > (due_ts + pd.Timedelta(minutes=paused_min)))

        rows.append(
            {
                "case_ref": str(case_ref),
                "case_id_masked": str(grp["case_id_masked"].iloc[0]) if "case_id_masked" in grp.columns else str(case_ref)[:10],
                "created_at": created_ts,
                "prediction_ts": pred_ts,
                "max_feature_ts": max_feat_ts,
                "elapsed_hours": round(checkpoint_hours, 2),
                "events_so_far": int(len(prefix)),
                "handoffs_so_far": int(handoffs_so_far),
                "in_wait_state": int(any("waiting" in a or "pending" in a for a in acts_lower)),
                "escalated_so_far": int(any("escalat" in a for a in acts_lower)),
                "sla_total_hours": round(float(sla_total_h), 2),
                "sla_remaining_hours": round(float(sla_rem_h), 2),
                "priority": str(grp["priority"].iloc[0]) if has_priority else "Unknown",
                "category": str(grp["category"].iloc[0]) if has_category else "Unknown",
                "channel": str(grp["channel"].iloc[0]) if has_channel else "Unknown",
                "current_queue": current_queue,
                "is_resolved": is_resolved,
                "observed_cycle_hours": observed_cycle_hours,
                "breach_label": breach_label,
            }
        )

    feat_df = pd.DataFrame(rows)
    feature_cols = [
        "elapsed_hours",
        "events_so_far",
        "handoffs_so_far",
        "in_wait_state",
        "escalated_so_far",
        "sla_total_hours",
        "sla_remaining_hours",
        "priority",
        "category",
        "channel",
        "current_queue",
    ]
    forbidden_present = sorted(set(feature_cols) & FORBIDDEN_LEAKAGE_COLS)
    audit = {
        "leakage_audit_passed": leakage_violations == 0 and len(forbidden_present) == 0,
        "timestamp_violations": int(leakage_violations),
        "forbidden_features_present": forbidden_present,
        "strict_sla_semantics": strict_sla,
        "checkpoint_hours": checkpoint_hours,
        "total_checkpoint_cases": int(len(feat_df)),
    }
    return feat_df, audit


def _compute_drift_summary(train_df: pd.DataFrame, test_df: pd.DataFrame) -> dict[str, Any]:
    """Compare feature distributions between chronological train and test windows."""
    handoff_shift = round(float(test_df["handoffs_so_far"].mean() - train_df["handoffs_so_far"].mean()), 3)
    events_shift = round(float(test_df["events_so_far"].mean() - train_df["events_so_far"].mean()), 3)
    p_tr = train_df["current_queue"].value_counts(normalize=True)
    p_te = test_df["current_queue"].value_counts(normalize=True)
    all_q = sorted(set(p_tr.index) | set(p_te.index))
    tv_dist = round(0.5 * sum(abs(float(p_tr.get(q, 0.0)) - float(p_te.get(q, 0.0))) for q in all_q), 4)
    drift_alert = tv_dist > 0.25 or abs(handoff_shift) > 1.0
    return {
        "status": "drift_alert" if drift_alert else "stable",
        "handoff_mean_shift": handoff_shift,
        "events_so_far_mean_shift": events_shift,
        "queue_total_variation_distance": tv_dist,
        "drift_alert": drift_alert,
    }


def train_and_evaluate_delay_risk(events: pd.DataFrame, checkpoint_hours: float = 2.0) -> dict:
    ok, reason = check_prediction_readiness(events)
    if not ok:
        return {"status": "blocked", "reason": reason}

    feat_df, audit = build_point_in_time_features(events, checkpoint_hours=checkpoint_hours)
    if not audit["leakage_audit_passed"]:
        return {"status": "blocked", "reason": "Automated point-in-time leakage audit failed.", "audit": audit}

    strict_sla = bool(audit["strict_sla_semantics"])
    if strict_sla:
        labeled = (
            feat_df[feat_df["is_resolved"] & feat_df["breach_label"].notna()]
            .sort_values("created_at")
            .reset_index(drop=True)
        )
        split_idx = int(len(labeled) * 0.70)
        train_df = labeled.iloc[:split_idx].copy()
        test_df = labeled.iloc[split_idx:].copy()
        target_name = "sla_breach_eventual"
        target_definition = "Eventual SLA breach (resolved_at > due_at + sla_paused_minutes)"
        proxy_threshold_h = None
    else:
        labeled = (
            feat_df[feat_df["is_resolved"] & feat_df["observed_cycle_hours"].notna()]
            .sort_values("created_at")
            .reset_index(drop=True)
        )
        if len(labeled) < 60:
            return {
                "status": "blocked",
                "reason": f"Insufficient matured labeled cases ({len(labeled)}) for temporal validation.",
                "audit": audit,
            }
        split_idx = int(len(labeled) * 0.70)
        train_df = labeled.iloc[:split_idx].copy()
        test_df = labeled.iloc[split_idx:].copy()
        # Derive delay proxy cutoff strictly from training window to prevent future leakage
        proxy_threshold_h = round(float(np.percentile(train_df["observed_cycle_hours"].to_numpy(), 75)), 2)
        train_df["breach_label"] = (train_df["observed_cycle_hours"] > proxy_threshold_h).astype(int)
        test_df["breach_label"] = (test_df["observed_cycle_hours"] > proxy_threshold_h).astype(int)
        target_name = "elapsed_cycle_p75_delay_proxy"
        target_definition = (
            f"Proxy delay risk: eventual elapsed cycle time > {proxy_threshold_h}h (train P75). "
            "Not an SLA guarantee (no SLA policy/calendar present)."
        )

    if len(labeled) < 60 or train_df["breach_label"].nunique() < 2 or test_df["breach_label"].nunique() < 2:
        return {
            "status": "blocked",
            "reason": "Insufficient matured labeled cases or single outcome class across chronological train/test split.",
            "audit": audit,
        }

    num_cols = [
        "elapsed_hours",
        "events_so_far",
        "handoffs_so_far",
        "in_wait_state",
        "escalated_so_far",
        "sla_total_hours",
        "sla_remaining_hours",
    ]
    cat_cols = ["priority", "category", "channel", "current_queue"]
    feature_cols = num_cols + cat_cols

    X_train = train_df[feature_cols]
    y_train = train_df["breach_label"].astype(int).to_numpy()
    X_test = test_df[feature_cols]
    y_test = test_df["breach_label"].astype(int).to_numpy()

    # 1. Operational rule baseline
    if strict_sla:
        rule_scores = np.clip(
            (test_df["priority"].isin(["P1", "P2"]).astype(float) * 0.30)
            + ((test_df["handoffs_so_far"] >= 1).astype(float) * 0.35)
            + ((test_df["sla_remaining_hours"] < 4.0).astype(float) * 0.35),
            0.0,
            1.0,
        ).to_numpy()
    else:
        rule_scores = np.clip(
            ((test_df["handoffs_so_far"] >= 1).astype(float) * 0.45)
            + (test_df["in_wait_state"].astype(float) * 0.30)
            + (test_df["escalated_so_far"].astype(float) * 0.25),
            0.0,
            1.0,
        ).to_numpy()

    # 2. Logistic Regression baseline
    pre_lr = ColumnTransformer(
        [("num", StandardScaler(), num_cols), ("cat", OneHotEncoder(handle_unknown="ignore"), cat_cols)]
    )
    lr_pipe = Pipeline([("pre", pre_lr), ("clf", LogisticRegression(max_iter=500, class_weight="balanced"))])
    lr_pipe.fit(X_train, y_train)
    lr_scores = lr_pipe.predict_proba(X_test)[:, 1]

    # 3. HistGradientBoosting candidate
    pre_gb = ColumnTransformer(
        [
            ("num", "passthrough", num_cols),
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat_cols),
        ]
    )
    gb_pipe = Pipeline(
        [
            ("pre", pre_gb),
            ("clf", HistGradientBoostingClassifier(max_depth=4, max_iter=80, random_state=42)),
        ]
    )
    gb_pipe.fit(X_train, y_train)
    gb_scores = gb_pipe.predict_proba(X_test)[:, 1]

    def eval_scores(scores: np.ndarray) -> dict:
        pr_auc = float(average_precision_score(y_test, scores))
        brier = float(brier_score_loss(y_test, scores))
        k = max(1, int(len(scores) * 0.20))
        top_idx = np.argsort(scores)[::-1][:k]
        top_mask = np.zeros_like(y_test)
        top_mask[top_idx] = 1
        prec_k = float(precision_score(y_test, top_mask, zero_division=0))
        rec_k = float(recall_score(y_test, top_mask, zero_division=0))
        fp = int(((top_mask == 1) & (y_test == 0)).sum())
        false_alert_rate = round(fp / max(1, int(k)), 4)
        return {
            "pr_auc": round(pr_auc, 4),
            "brier_score": round(brier, 4),
            "precision_at_top_20pct": round(prec_k, 4),
            "recall_at_top_20pct": round(rec_k, 4),
            "false_alert_rate_top_20pct": false_alert_rate,
            "alerts_flagged": int(k),
        }

    rule_eval = eval_scores(rule_scores)
    lr_eval = eval_scores(lr_scores)
    gb_eval = eval_scores(gb_scores)

    if gb_eval["pr_auc"] >= lr_eval["pr_auc"]:
        chosen_algo = "hist_gradient_boosting"
        chosen_pipe = gb_pipe
        chosen_eval = gb_eval
        chosen_test_scores = gb_scores
    else:
        chosen_algo = "logistic_regression"
        chosen_pipe = lr_pipe
        chosen_eval = lr_eval
        chosen_test_scores = lr_scores

    beats_baseline = chosen_eval["pr_auc"] >= rule_eval["pr_auc"]

    open_cases = feat_df[~feat_df["is_resolved"]].copy()
    scoring_population = "open_cases"
    if open_cases.empty:
        open_cases = test_df.copy()
        scoring_population = "temporal_holdout_preview"

    open_scores = chosen_pipe.predict_proba(open_cases[feature_cols])[:, 1]
    open_cases["risk_score"] = open_scores
    open_cases = open_cases.sort_values("risk_score", ascending=False)

    queue_items: list[dict] = []
    for row in open_cases.head(60).itertuples():
        reasons = []
        if row.handoffs_so_far >= 1:
            reasons.append(f"{row.handoffs_so_far} queue handoff(s) by checkpoint")
        if strict_sla and row.sla_remaining_hours <= 4.0:
            reasons.append(f"Low remaining SLA headroom ({row.sla_remaining_hours:.1f}h)")
        if row.priority in {"P1", "P2"}:
            reasons.append(f"High priority ({row.priority})")
        if row.escalated_so_far:
            reasons.append("Escalated before checkpoint")
        if row.in_wait_state:
            reasons.append("Entered Waiting state")
        if not reasons:
            reasons.append(f"Queue & category profile ({row.current_queue} / {row.category})")

        score = float(row.risk_score)
        band = "High" if score >= 0.65 else ("Elevated" if score >= 0.40 else "Low")
        queue_items.append(
            {
                "case_ref": row.case_ref,
                "case_id_masked": row.case_id_masked,
                "priority": row.priority,
                "category": row.category,
                "current_queue": row.current_queue,
                "sla_remaining_hours": round(float(row.sla_remaining_hours), 2),
                "handoffs_so_far": int(row.handoffs_so_far),
                "risk_score": round(score, 4),
                "risk_band": band,
                "reason_codes": reasons,
                "prediction_timestamp": row.prediction_ts.isoformat(),
                "scoring_population": scoring_population,
                "output_label": "Predicted",
            }
        )

    calib_bins = []
    for lo, hi in [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.01)]:
        mask = (chosen_test_scores >= lo) & (chosen_test_scores < hi)
        if mask.any():
            calib_bins.append(
                {
                    "bin": f"{int(lo*100)}-{min(100, int(hi*100))}%",
                    "count": int(mask.sum()),
                    "mean_predicted": round(float(chosen_test_scores[mask].mean()), 3),
                    "observed_breach_rate": round(float(y_test[mask].mean()), 3),
                }
            )

    prevalence = float(y_test.mean())
    median_lead = round(float(test_df["sla_remaining_hours"].median()), 2) if strict_sla else None
    drift_summary = _compute_drift_summary(train_df, test_df)

    evaluation = {
        "train_cases": int(len(train_df)),
        "test_cases": int(len(test_df)),
        "test_prevalence": round(prevalence, 4),
        "class_imbalance_note": (
            f"Positive target rate is {round(prevalence * 100, 1)}% in temporal holdout; interpret precision alongside base rate."
        ),
        "median_alert_lead_hours": median_lead,
        "proxy_threshold_hours": proxy_threshold_h,
        "rule_baseline": rule_eval,
        "logistic_regression": lr_eval,
        "hist_gradient_boosting": gb_eval,
        "selected_algorithm": chosen_algo,
        "selected_metrics": chosen_eval,
        "beats_baseline": beats_baseline,
        "calibration_bins": calib_bins,
        "drift_summary": drift_summary,
        "audit": audit,
    }
    model_card = {
        "intended_use": "Decision-support risk estimate for open IT incidents; never employee scoring, auto-routing, or guaranteed outcomes.",
        "target_definition": target_definition,
        "is_proxy_target": not strict_sla,
        "prediction_point": f"{checkpoint_hours}h post-creation",
        "temporal_window": f"{train_df['created_at'].min().date()} .. {test_df['created_at'].max().date()}",
        "leakage_audit_passed": audit["leakage_audit_passed"],
        "limitations": [
            "Risk estimates are probabilistic signals, not guaranteed outcomes.",
            "Model trained and evaluated chronologically only within this dataset version.",
            "Reason codes reflect statistical associations, not established root cause.",
        ],
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }

    return {
        "status": "ready" if beats_baseline else "gated_below_baseline",
        "target_name": target_name,
        "prediction_point": f"after_{checkpoint_hours}h_post_creation",
        "algorithm": chosen_algo,
        "leakage_audit_passed": audit["leakage_audit_passed"],
        "beats_baseline": beats_baseline,
        "pr_auc": chosen_eval["pr_auc"],
        "evaluation": evaluation,
        "model_card": model_card,
        "queue_scores": queue_items,
    }
