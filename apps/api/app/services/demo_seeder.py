"""One-click Showcase Demo Workspace seeder using verified synthetic datasets."""

from __future__ import annotations

import hashlib
from pathlib import Path
from uuid import uuid4

from sqlalchemy.orm import Session

from app.analytics.canonical import deserialize_canonical_frame
from app.core.auth import DEMO_PERSONAS
from app.core.config import settings
from app.db.models import (
    AnalysisRun,
    Dataset,
    DatasetVersion,
    Finding,
    ImprovementAction,
    InterventionReview,
    MappingProfile,
    Membership,
    ModelVersion,
    ScenarioRun,
    Workspace,
)
from app.jobs.tasks import execute_analyze_run, execute_validate_dataset
from app.modules.improvements.service import build_history_entry, compute_intervention_comparison
from app.modules.investigation.engine import run_segment_comparison
from app.modules.prediction.service import train_and_evaluate_delay_risk
from app.modules.simulation.service import run_scenario_simulation
from app.services.audit import record_audit
from app.services.storage import get_storage

REPO_ROOT = Path(__file__).resolve().parents[4]
SAMPLES_DIR = REPO_ROOT / "data" / "samples"

DEFAULT_SYNTHETIC_MAPPING = {
    "case_id": "case_id",
    "activity": "activity",
    "timestamp": "timestamp",
    "event_id": "event_id",
    "lifecycle": "lifecycle",
    "activity_instance_id": "activity_instance_id",
    "resource": "resource",
    "queue": "queue",
    "previous_queue": "previous_queue",
    "status": "status",
    "outcome": "outcome",
    "priority": "priority",
    "category": "category",
    "channel": "channel",
    "created_at": "created_at",
    "due_at": "due_at",
    "resolved_at": "resolved_at",
    "sla_paused_minutes": "sla_paused_minutes",
    "sla_policy_id": "sla_policy_id",
    "calendar_id": "calendar_id",
    "timezone": "UTC",
    "confirm_activity_semantics": True,
    "confirm_timezone": True,
}


def seed_demo_showcase(db: Session, actor_id: str) -> dict:
    baseline_path = SAMPLES_DIR / "synthetic_incidents_baseline.csv"
    followup_path = SAMPLES_DIR / "synthetic_incidents_followup.csv"
    if not baseline_path.exists() or not followup_path.exists():
        raise FileNotFoundError("Synthetic baseline/follow-up datasets not found in data/samples/.")

    ws = Workspace(
        name="IT Incident Showcase (Synthetic Q3–Q4 2026)",
        process_type="IT Incident Management",
        retention_days=180,
        created_by=actor_id,
    )
    db.add(ws)
    db.flush()

    # Add owner + demo role personas as workspace members so role switching works immediately
    db.add(Membership(workspace_id=ws.id, user_id=actor_id, role="owner"))
    for role_key, persona in DEMO_PERSONAS.items():
        if persona["user_id"] != actor_id:
            db.add(Membership(workspace_id=ws.id, user_id=persona["user_id"], role=role_key))
    db.flush()

    storage = get_storage()

    def _ingest_and_run(csv_path: Path, name: str, source_label: str, period_label: str) -> tuple[Dataset, DatasetVersion, AnalysisRun]:
        content = csv_path.read_bytes()
        checksum = hashlib.sha256(content).hexdigest()
        ds = Dataset(
            workspace_id=ws.id,
            name=name,
            source_label=source_label,
            source_format="csv",
            status="uploaded",
            created_by=actor_id,
        )
        db.add(ds)
        db.flush()

        ver_id = str(uuid4())
        q_key = f"workspaces/{ws.id}/quarantine/{ds.id}/{ver_id}/raw.csv"
        storage.put_bytes(q_key, content)
        ver = DatasetVersion(
            id=ver_id,
            dataset_id=ds.id,
            version_number=1,
            quarantine_object_key=q_key,
            raw_object_key=q_key,
            storage_zone="quarantine",
            checksum_sha256=checksum,
            byte_size=len(content),
            data_period_label=period_label,
            is_synthetic=True,
            source_attribution="OpsTrail Synthetic IT Incident Generator (No real customer data)",
            readiness_status="validating",
        )
        db.add(ver)
        db.flush()

        mp = MappingProfile(
            dataset_version_id=ver.id,
            profile_json=dict(DEFAULT_SYNTHETIC_MAPPING),
            confirmed_semantics={"activity": True, "timezone": True, "timezone_name": "UTC", "sla": True},
            created_by=actor_id,
        )
        db.add(mp)
        db.flush()
        ver.mapping_profile_id = mp.id
        db.commit()

        execute_validate_dataset(db, ver.id)

        run = AnalysisRun(
            workspace_id=ws.id,
            dataset_version_id=ver.id,
            mapping_profile_id=mp.id,
            status="queued",
            metric_version="1.0.0",
            filters_json={},
            created_by=actor_id,
        )
        db.add(run)
        db.commit()
        execute_analyze_run(db, run.id)
        db.refresh(run)
        return ds, ver, run

    ds_base, ver_base, run_base = _ingest_and_run(
        baseline_path,
        "synthetic_incidents_baseline.csv",
        "Synthetic ITSM Baseline (Q3 2026)",
        "2026-07-01 to 2026-09-30",
    )
    ds_foll, ver_foll, run_foll = _ingest_and_run(
        followup_path,
        "synthetic_incidents_followup.csv",
        "Synthetic ITSM Follow-up (Q4 2026)",
        "2026-10-01 to 2026-11-30",
    )

    # Create investigation finding on baseline ping-pong bottleneck
    base_events = deserialize_canonical_frame(
        storage.get_bytes(ver_base.canonical_object_key),
        ver_base.canonical_object_key,
    )
    inv = run_segment_comparison(
        base_events,
        outcome_metric="cycle_time_p90",
        dimension="ping_pong",
        target_value="True",
        reference_value="False",
    )
    finding = Finding(
        workspace_id=ws.id,
        run_id=run_base.id,
        finding_type="segment_comparison",
        metric_id=inv.get("metric_id", "M06"),
        metric_version="1.0.0",
        target_segment=inv.get("target_segment", "True"),
        reference_segment=inv.get("reference_segment", "False"),
        title=inv.get("title", "Ping-pong handoff loops associated with elevated P90 cycle time"),
        summary=inv.get("summary", ""),
        comparison_json=inv.get("comparison", {}),
        evidence_json=inv.get("evidence", {}),
        evidence_snapshot_json=inv.get("priority_dimensions", {}),
        limitations_json={"items": inv.get("limitations", [])},
        created_by=actor_id,
    )
    db.add(finding)
    db.flush()

    # Create owned improvement action + follow-up intervention review
    comp_review, rev_limits = compute_intervention_comparison(
        baseline_result=run_base.result_json or {},
        followup_result=run_foll.result_json or {},
        metric_id="M11",
    )
    action = ImprovementAction(
        workspace_id=ws.id,
        finding_id=finding.id,
        title="Introduce pre-assignment Database/Platform diagnostic checklist to reduce ping-pong",
        hypothesis="Adding structured DB vs Platform diagnostic criteria during Initial Triage is associated with lower inter-queue bounce and reduced P90 resolution time.",
        owner_label="Service Operations Lead",
        team_label="Database & Platform Queues",
        target_kpi="M11 Team Ping-Pong Rate",
        metric_id="M11",
        baseline_value=str(comp_review.get("baseline_value", "")),
        target_value="6.0 %",
        priority="high",
        effort_estimate="medium",
        controllability="high",
        status="reviewed",
        status_history_json=[
            build_history_entry(actor_id, "draft", "approved", "Reviewed finding evidence"),
            build_history_entry(actor_id, "approved", "in_progress", "Checklist rolled out for Q4"),
            build_history_entry(actor_id, "in_progress", "reviewed", "Measured against Q4 follow-up dataset"),
        ],
        due_date="2026-10-15",
        review_date="2026-12-01",
        intervention_note="Rolled out triage diagnostic gate for Database & Network queues on 2026-10-01.",
        created_by=actor_id,
    )
    db.add(action)
    db.flush()

    review = InterventionReview(
        workspace_id=ws.id,
        action_id=action.id,
        baseline_run_id=run_base.id,
        follow_up_run_id=run_foll.id,
        comparison_json=comp_review,
        limitations_json={"items": rev_limits},
        notes="Follow-up Q4 synthetic cohort shows ping-pong rate drop alongside improved P90 cycle time.",
        reviewed_by=actor_id,
    )
    db.add(review)

    # P1 Delay-Risk & Scenario Simulation remain strictly gated unless enabled
    if settings.FEATURE_DELAY_RISK:
        ml_res = train_and_evaluate_delay_risk(base_events, checkpoint_hours=2.0)
        if ml_res.get("status") in {"ready", "gated_below_baseline"}:
            db.add(
                ModelVersion(
                    workspace_id=ws.id,
                    run_id=run_base.id,
                    target_name=ml_res["target_name"],
                    prediction_point=ml_res["prediction_point"],
                    algorithm=ml_res["algorithm"],
                    status=ml_res["status"],
                    leakage_audit_passed=ml_res["leakage_audit_passed"],
                    beats_baseline=ml_res["beats_baseline"],
                    pr_auc=ml_res["pr_auc"],
                    evaluation_json=ml_res["evaluation"],
                    model_card_json=ml_res["model_card"],
                    queue_scores_json=ml_res["queue_scores"],
                    created_by=actor_id,
                )
            )

    if settings.FEATURE_SCENARIO_SIMULATION:
        sim_res = run_scenario_simulation(
            base_events,
            title="Add +1 resolver & cut ping-pong loops by 50%",
            resolver_capacity_baseline=4,
            capacity_delta=1,
            ping_pong_reduction_pct=50.0,
        )
        if sim_res.get("status") == "ready":
            db.add(
                ScenarioRun(
                    workspace_id=ws.id,
                    run_id=run_base.id,
                    title=sim_res["title"],
                    simulation_level=sim_res["simulation_level"],
                    inputs_json=sim_res["inputs"],
                    assumptions_json={"items": sim_res["assumptions"]},
                    outputs_json=sim_res["outputs"],
                    calibration_json=sim_res["calibration"],
                    created_by=actor_id,
                )
            )

    record_audit(
        db,
        actor_id,
        "workspace.demo_seeded",
        "workspace",
        ws.id,
        ws.id,
        {"baseline_run_id": run_base.id, "followup_run_id": run_foll.id},
    )
    db.commit()

    return {
        "workspace_id": ws.id,
        "workspace_name": ws.name,
        "baseline_dataset_id": ds_base.id,
        "baseline_run_id": run_base.id,
        "followup_dataset_id": ds_foll.id,
        "followup_run_id": run_foll.id,
        "finding_id": finding.id,
        "action_id": action.id,
    }
