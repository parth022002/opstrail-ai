import pandas as pd
from opstrail_analytics import ANALYTICS_PACKAGE_VERSION
from opstrail_analytics.evidence.comparison import run_segment_comparison
from opstrail_analytics.ingestion.validation import VALIDATION_VERSION, validate_frame
from opstrail_analytics.metrics.dictionary import METRIC_VERSION
from opstrail_analytics.normalization.canonical import (
    deserialize_canonical_frame,
    serialize_canonical_frame,
    to_canonical,
)
from opstrail_analytics.process_mining.discovery import (
    build_case_timeline,
    discover_process,
)
from opstrail_analytics.process_mining.duckdb_queries import (
    query_activity_frequency_duckdb,
    query_filtered_case_summary_duckdb,
    query_parquet_metadata_duckdb,
    query_transition_counts_duckdb,
)


def test_deterministic_tie_breaker_and_golden_metrics():
    # Identical timestamps on E2/E3 in C1 must order deterministically by event_id / source_row_index
    rows = [
        ("E1", "C1", "Ticket Created", "2026-08-01T00:00:00Z", "Service Desk", "P2", "2026-08-01T00:00:00Z", "2026-08-01T05:00:00Z", "2026-08-01T04:00:00Z"),
        ("E2", "C1", "Assigned", "2026-08-01T01:00:00Z", "Database Team", "P2", "2026-08-01T00:00:00Z", "2026-08-01T05:00:00Z", "2026-08-01T04:00:00Z"),
        ("E3", "C1", "Work Started", "2026-08-01T01:00:00Z", "Database Team", "P2", "2026-08-01T00:00:00Z", "2026-08-01T05:00:00Z", "2026-08-01T04:00:00Z"),
        ("E4", "C1", "Resolved", "2026-08-01T04:00:00Z", "Database Team", "P2", "2026-08-01T00:00:00Z", "2026-08-01T05:00:00Z", "2026-08-01T04:00:00Z"),
    ]
    df = pd.DataFrame(
        rows,
        columns=["event_id", "case_id", "activity", "timestamp", "queue", "priority", "created_at", "due_at", "resolved_at"],
    )
    mapping = {c: c for c in df.columns}
    mapping["timezone"] = "UTC"
    mapping["confirm_timezone"] = True

    canonical, dq = validate_frame(df, mapping, hmac_key="golden-fixture-key")
    assert ANALYTICS_PACKAGE_VERSION == "1.0.0"
    assert VALIDATION_VERSION == "1.0.0"
    assert METRIC_VERSION == "1.0.0"
    assert dq["source_rows"] == 4
    assert dq["accepted_rows"] == 4
    assert dq["timestamp_ties"] == 1
    assert dq["semantic_readiness"]["sla_adherence"]["ready"] is True

    # Replay discovery twice and confirm identical deterministic outputs
    run1 = discover_process(canonical)
    run2 = discover_process(canonical)
    assert run1 == run2
    assert run1["variants"][0]["steps"] == ["Ticket Created", "Assigned", "Work Started", "Resolved"]

    edges = {(e["source"], e["target"]): e["count"] for e in run1["process"]["edges"]}
    assert edges[("Ticket Created", "Assigned")] == 1
    assert edges[("Assigned", "Work Started")] == 1
    assert edges[("Work Started", "Resolved")] == 1

    timeline = build_case_timeline(canonical, canonical["case_ref"].iloc[0])
    assert [t["activity"] for t in timeline] == ["Ticket Created", "Assigned", "Work Started", "Resolved"]
    assert timeline[2]["wait_since_prev_hours"] == 0.0


def test_sla_guard_blocks_due_date_without_sla_semantics():
    # Supplying due_at WITHOUT priority, sla_policy_id, calendar_id, or sla_paused_minutes must NOT fabricate SLA compliance
    df = pd.DataFrame(
        {
            "case_id": ["C1", "C1"],
            "activity": ["Ticket Created", "Resolved"],
            "timestamp": ["2026-08-01T00:00:00Z", "2026-08-01T02:00:00Z"],
            "due_at": ["2026-08-01T04:00:00Z", "2026-08-01T04:00:00Z"],
        }
    )
    mapping = {"case_id": "case_id", "activity": "activity", "timestamp": "timestamp", "due_at": "due_at", "timezone": "UTC", "confirm_timezone": True}
    canonical, dq = validate_frame(df, mapping, hmac_key="golden-fixture-key")
    assert dq["semantic_readiness"]["sla_adherence"]["ready"] is False
    res = discover_process(canonical)
    m = {x["metric_id"]: x for x in res["metrics"]}
    assert m["M14"]["status"] == "unavailable"


def test_deterministic_segment_comparison_with_min_n():
    df = pd.DataFrame(
        {
            "case_id": ["A1", "A1", "A1", "A2", "A2", "B1", "B1"],
            "activity": ["Ticket Created", "Assigned", "Resolved", "Ticket Created", "Resolved", "Ticket Created", "Resolved"],
            "timestamp": [
                "2026-08-01T00:00:00Z", "2026-08-01T02:00:00Z", "2026-08-01T10:00:00Z",
                "2026-08-01T00:00:00Z", "2026-08-01T10:00:00Z",
                "2026-08-01T00:00:00Z", "2026-08-01T02:00:00Z",
            ],
            "queue": ["SD", "DB", "SD", "SD", "DB", "SD", "SD"],
        }
    )
    canonical = to_canonical(df, {"case_id": "case_id", "activity": "activity", "timestamp": "timestamp", "queue": "queue"}, hmac_key="golden")
    comp = run_segment_comparison(canonical, outcome_metric="cycle_time_p90", dimension="ping_pong", target_value="True", reference_value="False", min_n=30)
    assert comp["status"] == "ready"
    assert comp["comparison"]["low_sample_warning"] is True
    assert comp["comparison"]["absolute_diff"] > 0


def test_pandera_schema_and_duckdb_parquet_equivalence():
    df = pd.DataFrame(
        {
            "case_id": ["INC-1", "INC-1", "INC-2", "INC-2", "INC-3"],
            "activity": ["Ticket Created", "Resolved", "Ticket Created", "Resolved", "Ticket Created"],
            "timestamp": [
                "2026-08-01T00:00:00Z",
                "2026-08-01T03:00:00Z",
                "2026-08-02T00:00:00Z",
                "2026-08-02T05:00:00Z",
                "bad-timestamp",
            ],
            "queue": ["SD", "DB", "SD", "SD", "SD"],
            "priority": ["P1", "P1", "P2", "P2", "P2"],
        }
    )
    mapping = {"case_id": "case_id", "activity": "activity", "timestamp": "timestamp", "queue": "queue", "priority": "priority", "timezone": "UTC", "confirm_timezone": True}
    canonical, dq = validate_frame(df, mapping, hmac_key="golden-key")
    assert dq["rejected_rows"] == 1
    assert dq["accepted_rows"] == 4
    assert dq["pandera_validation"]["passed"] is True
    assert dq["quality_score"] < 100.0
    assert "quality_score_formula" in dq

    raw_bytes, ext = serialize_canonical_frame(canonical)
    assert ext == "canonical.parquet"
    meta = query_parquet_metadata_duckdb(raw_bytes)
    assert meta["row_count"] == 4

    restored = deserialize_canonical_frame(raw_bytes, ext)
    assert len(restored) == 4
    assert str(restored["timestamp"].dtype).endswith("UTC]")

    # Verify DuckDB analytical queries match DFG transition counts
    discovered = discover_process(restored)
    duck_edges = {(e["source"], e["target"]): e["count"] for e in query_transition_counts_duckdb(restored)}
    py_edges = {(e["source"], e["target"]): e["count"] for e in discovered["process"]["edges"]}
    assert duck_edges == py_edges

    acts = {a["activity"]: a["event_count"] for a in query_activity_frequency_duckdb(restored)}
    assert acts["Ticket Created"] == 2
    assert acts["Resolved"] == 2

    cases = query_filtered_case_summary_duckdb(restored, priority="P1")
    assert len(cases) == 1
    assert cases[0]["elapsed_hours"] == 3.0
