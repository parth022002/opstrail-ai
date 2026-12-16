import pandas as pd

from app.analytics.canonical import to_canonical
from app.analytics.process_mining import discover_process
from app.analytics.validation import validate_frame


def test_known_answer_m01_to_m17_and_semantic_gates():
    # Hand-crafted 3-case log:
    # C1: resolved in 4h, 2 handoffs (SD -> DB -> Platform -> DB = ping-pong!), paired Work Started/Completed = 1h, SLA met (due 6h)
    # C2: resolved in 10h, 1 handoff (SD -> Net), reopened once, SLA breached (due 5h)
    # C3: still open (no Resolved), age 2h relative to max timestamp
    rows = [
        # C1
        ("E1", "C1", "Ticket Created", "2026-08-01T00:00:00Z", "complete", "A1", "Portal", "Service Desk", "P2", "Open", "2026-08-01T00:00:00Z", "2026-08-01T06:00:00Z", "2026-08-01T04:00:00Z", 0),
        ("E2", "C1", "First Response", "2026-08-01T00:30:00Z", "complete", "A2", "Ag1", "Service Desk", "P2", "In Progress", "2026-08-01T00:00:00Z", "2026-08-01T06:00:00Z", "2026-08-01T04:00:00Z", 0),
        ("E3", "C1", "Assigned", "2026-08-01T01:00:00Z", "complete", "A3", "Ag1", "Database Team", "P2", "In Progress", "2026-08-01T00:00:00Z", "2026-08-01T06:00:00Z", "2026-08-01T04:00:00Z", 0),
        ("E4", "C1", "Work Started", "2026-08-01T01:30:00Z", "start", "W1", "Eng1", "Platform Team", "P2", "In Progress", "2026-08-01T00:00:00Z", "2026-08-01T06:00:00Z", "2026-08-01T04:00:00Z", 0),
        ("E5", "C1", "Work Completed", "2026-08-01T02:30:00Z", "complete", "W1", "Eng1", "Database Team", "P2", "In Progress", "2026-08-01T00:00:00Z", "2026-08-01T06:00:00Z", "2026-08-01T04:00:00Z", 0),
        ("E6", "C1", "Resolved", "2026-08-01T04:00:00Z", "complete", "A6", "Eng1", "Database Team", "P2", "Resolved", "2026-08-01T00:00:00Z", "2026-08-01T06:00:00Z", "2026-08-01T04:00:00Z", 0),
        # C2
        ("E7", "C2", "Ticket Created", "2026-08-01T00:00:00Z", "complete", "B1", "Email", "Service Desk", "P1", "Open", "2026-08-01T00:00:00Z", "2026-08-01T05:00:00Z", "2026-08-01T10:00:00Z", 0),
        ("E8", "C2", "Assigned", "2026-08-01T01:00:00Z", "complete", "B2", "Ag2", "Network Team", "P1", "In Progress", "2026-08-01T00:00:00Z", "2026-08-01T05:00:00Z", "2026-08-01T10:00:00Z", 0),
        ("E9", "C2", "Resolved", "2026-08-01T06:00:00Z", "complete", "B3", "Eng2", "Network Team", "P1", "Resolved", "2026-08-01T00:00:00Z", "2026-08-01T05:00:00Z", "2026-08-01T10:00:00Z", 0),
        ("E10", "C2", "Reopened", "2026-08-01T08:00:00Z", "complete", "B4", "Email", "Network Team", "P1", "Reopened", "2026-08-01T00:00:00Z", "2026-08-01T05:00:00Z", "2026-08-01T10:00:00Z", 0),
        ("E11", "C2", "Resolved", "2026-08-01T10:00:00Z", "complete", "B5", "Eng2", "Network Team", "P1", "Resolved", "2026-08-01T00:00:00Z", "2026-08-01T05:00:00Z", "2026-08-01T10:00:00Z", 0),
        # C3 (open)
        ("E12", "C3", "Ticket Created", "2026-08-01T08:00:00Z", "complete", "C1", "Portal", "Service Desk", "P3", "Open", "2026-08-01T08:00:00Z", "2026-08-02T08:00:00Z", "", 0),
    ]
    frame = pd.DataFrame(
        rows,
        columns=[
            "event_id", "case_id", "activity", "timestamp", "lifecycle", "activity_instance_id",
            "resource", "queue", "priority", "status", "created_at", "due_at", "resolved_at", "sla_paused_minutes",
        ],
    )
    mapping = {col: col for col in frame.columns}
    mapping["timezone"] = "UTC"
    mapping["confirm_timezone"] = True
    mapping["confirm_activity_semantics"] = True

    canonical, dq = validate_frame(frame, mapping)
    assert dq["case_classification"]["completed"] == 2
    assert dq["case_classification"]["open"] == 1
    assert dq["semantic_readiness"]["sla_adherence"]["ready"] is True
    assert dq["semantic_readiness"]["activity_processing_time"]["ready"] is True

    res = discover_process(canonical)
    m = {x["metric_id"]: x for x in res["metrics"]}
    assert m["M01"]["value"] == 3
    assert m["M02"]["value"] == 2
    assert m["M04"]["value"] == 0.5  # C1 first response = 0.5h
    assert m["M06"]["value"] == 7.0  # median(4h, 10h)
    assert m["M08"]["value"] == 1.0  # W1 paired 01:30..02:30
    assert m["M11"]["value"] == 33.33  # 1 ping-pong (C1) out of 3 cases
    assert m["M13"]["value"] == 50.0  # 1 reopened (C2) out of 2 resolved
    assert m["M14"]["value"] == 50.0  # 1 met (C1), 1 breached (C2)
    assert m["M15"]["value"] == 2.0  # C3 open from 08:00 to 10:00


def test_missing_sla_and_queue_mark_metrics_unavailable():
    frame = pd.DataFrame(
        {
            "case_id": ["X1", "X1"],
            "activity": ["Ticket Created", "Resolved"],
            "timestamp": ["2026-08-01T00:00:00Z", "2026-08-01T03:00:00Z"],
        }
    )
    canonical = to_canonical(frame, {"case_id": "case_id", "activity": "activity", "timestamp": "timestamp", "timezone": "UTC"})
    res = discover_process(canonical)
    m = {x["metric_id"]: x for x in res["metrics"]}
    assert m["M14"]["status"] == "unavailable"
    assert m["M10"]["status"] == "unavailable"
    assert m["M08"]["status"] == "unavailable"
