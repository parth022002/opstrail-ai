import pandas as pd

from app.analytics.canonical import to_canonical
from app.modules.improvements.service import validate_status_transition
from app.modules.investigation.engine import run_segment_comparison
from app.modules.reporting.exporter import (
    generate_analysis_pdf,
    generate_kpi_csv,
    neutralize_csv_cell,
)


def test_csv_formula_neutralization_t05():
    assert neutralize_csv_cell("=HYPERLINK(\"http://evil\",\"click\")").startswith("'=")
    assert neutralize_csv_cell("+cmd|'/C calc'!A0").startswith("'+")
    assert neutralize_csv_cell("-1+1").startswith("'-")
    assert neutralize_csv_cell("@SUM(1,2)").startswith("'@")
    assert neutralize_csv_cell("Normal Label") == "Normal Label"


def test_action_lifecycle_validation_and_reason_rule():
    validate_status_transition("draft", "approved")
    validate_status_transition("approved", "in_progress")
    try:
        validate_status_transition("draft", "closed")
        raise AssertionError("Should reject invalid draft -> closed transition")
    except ValueError:
        pass
    try:
        validate_status_transition("approved", "cancelled", reason="")
        raise AssertionError("Should require reason for cancellation")
    except ValueError:
        pass
    validate_status_transition("approved", "cancelled", reason="Superseded by new triage flow")


def test_segment_comparison_and_pdf_export():
    rows = []
    for i in range(40):
        cid = f"C-{i}"
        is_pp = i < 15
        q = "Database Team" if is_pp else "Application Team"
        dur = 12 if is_pp else 3
        rows.append((cid, "Ticket Created", f"2026-08-0{(i%9)+1}T00:00:00Z", "Service Desk"))
        if is_pp:
            rows.append((cid, "Assigned", f"2026-08-0{(i%9)+1}T01:00:00Z", "Database Team"))
            rows.append((cid, "Assigned", f"2026-08-0{(i%9)+1}T02:00:00Z", "Platform Team"))
            rows.append((cid, "Assigned", f"2026-08-0{(i%9)+1}T03:00:00Z", "Database Team"))
        else:
            rows.append((cid, "Assigned", f"2026-08-0{(i%9)+1}T01:00:00Z", q))
        rows.append((cid, "Resolved", f"2026-08-0{(i%9)+1}T{dur:02d}:00:00Z", q))

    frame = pd.DataFrame(rows, columns=["case_id", "activity", "timestamp", "queue"])
    canonical = to_canonical(frame, {"case_id": "case_id", "activity": "activity", "timestamp": "timestamp", "queue": "queue", "timezone": "UTC"})
    comp = run_segment_comparison(canonical, outcome_metric="cycle_time_p90", dimension="ping_pong", target_value="True", reference_value="False")
    assert comp["status"] == "ready"
    assert comp["comparison"]["target_n"] == 15
    assert comp["comparison"]["low_sample_warning"] is True  # < 30
    assert comp["comparison"]["absolute_diff"] > 0

    pdf_bytes = generate_analysis_pdf(
        workspace_name="Test WS",
        dataset_name="=EVIL_NAME",
        source_checksum="abc123",
        is_synthetic=True,
        run_id="run-1",
        readiness={"status": "ready", "source_rows": len(frame), "accepted_rows": len(canonical), "rejected_rows": 0, "duplicate_candidates": 0},
        result={"summary": {"case_count": 40, "event_count": len(canonical), "resolved_case_count": 40, "open_case_count": 0}, "metrics": [], "variants": []},
        findings=[],
        actions=[],
        manifest={"metric_version": "1.0.0", "output_sha256": "def456"},
    )
    assert pdf_bytes.startswith(b"%PDF")

    csv_bytes = generate_kpi_csv(
        dataset_name="=CMD()",
        dataset_version_id="v1",
        run_id="r1",
        result={"metrics": [{"metric_id": "M01", "metric_version": "1.0.0", "label": "Cases", "status": "observed", "value": 40}]},
        is_synthetic=True,
    )
    assert b"'=CMD()" in csv_bytes
