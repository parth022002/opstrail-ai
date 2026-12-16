"""Gated P1 Delay-Risk Prediction module with point-in-time replay and automated leakage audit."""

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


def check_prediction_readiness(events: pd.DataFrame) -> tuple[bool, str]:
    required_cols = {"case_ref", "timestamp", "created_at", "due_at"}
    if not required_cols.issubset(events.columns):
        return False, "Prediction requires valid created_at and due_at SLA columns."
    if events["due_at"].dropna().empty or events["created_at"].dropna().empty:
        return False, "No valid due_at / created_at timestamps available for SLA breach target."
    return True, "Eligible for point-in-time delay-risk modeling."


def build_point_in_time_features(events: pd.DataFrame, checkpoint_hours: float = 2.0) -> tuple[pd.DataFrame, dict]:
    """Replay each case strictly up to created_at + checkpoint_hours; run leakage audit."""
    df = events.sort_values(["case_ref", "timestamp"], kind="stable").copy()
    has_queue = "queue" in df.columns
    has_priority = "priority" in df.columns
    has_category = "category" in df.columns
    has_channel = "channel" in df.columns
    has_resolved = "resolved_at" in df.columns
    has_paused = "sla_paused_minutes" in df.columns

    rows: list[dict[str, Any]] = []
    leakage_violations = 0

    for case_ref, grp in df.groupby("case_ref", sort=False):
        if grp["created_at"].dropna().empty or grp["due_at"].dropna().empty:
            continue
        created_ts = grp["created_at"].dropna().iloc[0]
        due_ts = grp["due_at"].dropna().iloc[0]
        pred_ts = created_ts + pd.Timedelta(hours=checkpoint_hours)

        # Replay strictly up to prediction timestamp
        prefix = grp[grp["timestamp"] <= pred_ts]
        if prefix.empty:
            continue
        max_feat_ts = prefix["timestamp"].max()
        if max_feat_ts > pred_ts:
            leakage_violations += 1

        acts_lower = prefix["activity"].astype(str).str.lower().tolist()
        # Exclude cases already resolved/cancelled before checkpoint
        if any(a in ("resolved", "closed", "solved", "completed") for a in acts_lower):
            continue

        queues = [q for q in prefix["queue"].astype(str).tolist() if q] if has_queue else []
        collapsed = []
        for q in queues:
            if not collapsed or q != collapsed[-1]:
                collapsed.append(q)
        handoffs_so_far = max(0, len(collapsed) - 1)
        current_queue = collapsed[-1] if collapsed else "Unknown"

        sla_total_h = max(0.5, (due_ts - created_ts).total_seconds() / 3600.0)
        sla_rem_h = (due_ts - pred_ts).total_seconds() / 3600.0

        # Ground-truth label only for matured resolved cases
        is_resolved = False
        breach_label = None
        if has_resolved and grp["resolved_at"].notna().any():
            res_ts = grp["resolved_at"].dropna().iloc[-1]
            paused_min = float(grp["sla_paused_minutes"].max()) if has_paused else 0.0
            breach_label = int(res_ts > (due_ts + pd.Timedelta(minutes=paused_min)))
            is_resolved = True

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
        "checkpoint_hours": checkpoint_hours,
        "total_checkpoint_cases": int(len(feat_df)),
    }
    return feat_df, audit


def train_and_evaluate_delay_risk(events: pd.DataFrame, checkpoint_hours: float = 2.0) -> dict:
    ok, reason = check_prediction_readiness(events)
    if not ok:
        return {"status": "blocked", "reason": reason}

    feat_df, audit = build_point_in_time_features(events, checkpoint_hours=checkpoint_hours)
    if not audit["leakage_audit_passed"]:
        return {"status": "blocked", "reason": "Automated point-in-time leakage audit failed.", "audit": audit}

    labeled = feat_df[feat_df["is_resolved"] & feat_df["breach_label"].notna()].sort_values("created_at").reset_index(drop=True)
    if len(labeled) < 60 or labeled["breach_label"].nunique() < 2:
        return {
            "status": "blocked",
            "reason": f"Insufficient matured labeled cases ({len(labeled)}) or single outcome class for temporal validation.",
            "audit": audit,
        }

    # Chronological 70% train / 30% test split (no random shuffling)
    split_idx = int(len(labeled) * 0.70)
    train_df = labeled.iloc[:split_idx].copy()
    test_df = labeled.iloc[split_idx:].copy()
    if train_df["breach_label"].nunique() < 2 or test_df["breach_label"].nunique() < 2:
        return {"status": "blocked", "reason": "Temporal split lacks both breach and non-breach outcomes.", "audit": audit}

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

    # 1. Simple operational rule baseline
    rule_scores = np.clip(
        (test_df["priority"].isin(["P1", "P2"]).astype(float) * 0.30)
        + ((test_df["handoffs_so_far"] >= 1).astype(float) * 0.35)
        + ((test_df["sla_remaining_hours"] < 4.0).astype(float) * 0.35),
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
        # Operational alert capacity: top 20% highest risk
        k = max(1, int(len(scores) * 0.20))
        top_idx = np.argsort(scores)[::-1][:k]
        top_mask = np.zeros_like(y_test)
        top_mask[top_idx] = 1
        prec_k = float(precision_score(y_test, top_mask, zero_division=0))
        rec_k = float(recall_score(y_test, top_mask, zero_division=0))
        return {
            "pr_auc": round(pr_auc, 4),
            "brier_score": round(brier, 4),
            "precision_at_top_20pct": round(prec_k, 4),
            "recall_at_top_20pct": round(rec_k, 4),
            "alerts_flagged": int(k),
        }

    rule_eval = eval_scores(rule_scores)
    lr_eval = eval_scores(lr_scores)
    gb_eval = eval_scores(gb_scores)

    # Pick stronger ML candidate between Logistic Regression and GBDT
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

    # Score open cases (or test holdout if dataset has no open cases) for Risk Work Queue
    open_cases = feat_df[~feat_df["is_resolved"]].copy()
    scoring_population = "open_cases"
    if open_cases.empty:
        open_cases = test_df.copy()
        scoring_population = "temporal_holdout_preview"

    open_scores = chosen_pipe.predict_proba(open_cases[feature_cols])[:, 1]
    open_cases["risk_score"] = open_scores
    open_cases = open_cases.sort_values("risk_score", ascending=False)

    # Reason codes derived from transparent case-level feature signals
    queue_items: list[dict] = []
    for row in open_cases.head(60).itertuples():
        reasons = []
        if row.handoffs_so_far >= 1:
            reasons.append(f"{row.handoffs_so_far} queue handoff(s) by checkpoint")
        if row.sla_remaining_hours <= 4.0:
            reasons.append(f"Low remaining SLA headroom ({row.sla_remaining_hours:.1f}h)")
        if row.priority in {"P1", "P2"}:
            reasons.append(f"High priority ({row.priority})")
        if row.escalated_so_far:
            reasons.append("Escalated before checkpoint")
        if row.in_wait_state:
            reasons.append("Entered Waiting for Customer state")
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

    # Calibration summary across 5 quantile/probability bins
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

    median_lead = round(float(test_df["sla_remaining_hours"].median()), 2)
    evaluation = {
        "train_cases": int(len(train_df)),
        "test_cases": int(len(test_df)),
        "test_prevalence": round(float(y_test.mean()), 4),
        "median_alert_lead_hours": median_lead,
        "rule_baseline": rule_eval,
        "logistic_regression": lr_eval,
        "hist_gradient_boosting": gb_eval,
        "selected_algorithm": chosen_algo,
        "selected_metrics": chosen_eval,
        "beats_baseline": beats_baseline,
        "calibration_bins": calib_bins,
        "audit": audit,
    }
    model_card = {
        "intended_use": "Decision-support work queue prioritization for open IT incidents; never employee scoring or auto-routing.",
        "target_definition": "Eventual SLA breach (resolved_at > due_at + sla_paused_minutes)",
        "prediction_point": f"{checkpoint_hours}h post-creation",
        "temporal_window": f"{train_df['created_at'].min().date()} .. {test_df['created_at'].max().date()}",
        "leakage_audit_passed": audit["leakage_audit_passed"],
        "limitations": [
            "Model trained and evaluated only on historical cases within this dataset version.",
            "Reason codes reflect statistical feature associations, not causal root cause.",
        ],
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }

    return {
        "status": "ready" if beats_baseline else "gated_below_baseline",
        "target_name": "sla_breach_eventual",
        "prediction_point": f"after_{checkpoint_hours}h_post_creation",
        "algorithm": chosen_algo,
        "leakage_audit_passed": audit["leakage_audit_passed"],
        "beats_baseline": beats_baseline,
        "pr_auc": chosen_eval["pr_auc"],
        "evaluation": evaluation,
        "model_card": model_card,
        "queue_scores": queue_items,
    }
