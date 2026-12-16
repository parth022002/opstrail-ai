from pathlib import Path

import pandas as pd

from app.analytics.canonical import to_canonical
from app.modules.ai.benchmark import run_30_question_benchmark
from app.modules.prediction.service import train_and_evaluate_delay_risk
from app.modules.simulation.service import run_scenario_simulation

REPO_ROOT = Path(__file__).resolve().parents[3]
BASELINE_CSV = REPO_ROOT / "data" / "samples" / "synthetic_incidents_baseline.csv"


def _load_baseline_canonical() -> pd.DataFrame:
    raw = pd.read_csv(BASELINE_CSV, low_memory=False)
    mapping = {col: col for col in raw.columns}
    mapping["timezone"] = "UTC"
    mapping["confirm_timezone"] = True
    mapping["confirm_activity_semantics"] = True
    return to_canonical(raw, mapping)


def test_p1_delay_risk_leakage_audit_and_temporal_eval():
    events = _load_baseline_canonical()
    res = train_and_evaluate_delay_risk(events, checkpoint_hours=2.0)
    assert res["leakage_audit_passed"] is True
    assert res["evaluation"]["audit"]["timestamp_violations"] == 0
    assert res["evaluation"]["train_cases"] > 0
    assert res["evaluation"]["test_cases"] > 0
    assert res["pr_auc"] > 0
    assert len(res["queue_scores"]) > 0
    assert res["queue_scores"][0]["output_label"] == "Predicted"


def test_p1_simpy_simulation_and_sensitivity():
    events = _load_baseline_canonical()
    sim = run_scenario_simulation(
        events,
        resolver_capacity_baseline=4,
        capacity_delta=1,
        ping_pong_reduction_pct=50.0,
    )
    assert sim["status"] == "ready"
    assert sim["output_label"] == "Simulated estimate"
    base_sim = sim["outputs"]["level2_simpy_baseline"]
    scen_sim = sim["outputs"]["level2_simpy_scenario"]
    assert base_sim["p90_sensitivity_min"] <= base_sim["p90_cycle_hours"] <= base_sim["p90_sensitivity_max"]
    assert scen_sim["p90_cycle_hours"] <= base_sim["p90_cycle_hours"]


def test_p1_ai_30_question_benchmark_100_percent():
    events = _load_baseline_canonical()
    bench = run_30_question_benchmark(events, run_id="test-benchmark-run")
    assert bench["total_questions"] == 30
    assert bench["passed_questions"] == 30, f"Failed questions: {[r for r in bench['results'] if not r['passed']]}"
    assert bench["gate_passed"] is True
