from datetime import datetime, timedelta, timezone

from app.db.models import AnalysisRun


def test_correlation_ids_and_error_envelope_and_readiness(client, auth_headers):
    ready = client.get("/api/v1/ready")
    assert ready.status_code == 200
    assert ready.json()["checks"]["database"] == "ok"
    assert "X-Request-ID" in ready.headers
    assert "X-Correlation-ID" in ready.headers

    # Propagates client-supplied X-Correlation-ID into unified ErrorEnvelope on failure
    err = client.get(
        "/api/v1/workspaces/nonexistent-ws/overview",
        headers={**auth_headers, "X-Correlation-ID": "corr-trace-999"},
    )
    assert err.status_code == 404
    body = err.json()
    assert body["code"] == "NOT_FOUND"
    assert body["correlation_id"] == "corr-trace-999"
    assert body["request_id"]
    assert body["detail"] == body["message"]


def test_p1_gates_disabled_by_default(client):
    gates = client.get("/api/v1/system/gates").json()["gates"]
    assert gates["delay_risk_prediction"] is False
    assert gates["scenario_simulation"] is False
    assert gates["ai_analyst"] is False
    assert gates["conformance_checking"] is False


def test_upload_magic_sniffing_quarantine_promotion_idempotency_and_concurrency(client, auth_headers):
    ws = client.post("/api/v1/workspaces", headers=auth_headers, json={"name": "Hardening WS"}).json()
    ws_id = ws["id"]

    # Reject disguised ZIP / executable payloads
    bad = client.post(
        f"/api/v1/workspaces/{ws_id}/datasets",
        headers=auth_headers,
        files={"file": ("fake.csv", b"PK\x03\x04binaryzip", "text/csv")},
    )
    assert bad.status_code == 400
    assert bad.json()["code"] == "BAD_REQUEST"

    # Reject >120 columns
    wide_header = ",".join(f"c{i}" for i in range(130)) + "\n" + ",".join("1" for _ in range(130))
    too_wide = client.post(
        f"/api/v1/workspaces/{ws_id}/datasets",
        headers=auth_headers,
        files={"file": ("wide.csv", wide_header.encode("utf-8"), "text/csv")},
    )
    assert too_wide.status_code == 201  # staged in quarantine
    wide_ds_id = too_wide.json()["dataset_id"]
    assert too_wide.json()["storage_zone"] == "quarantine"
    # Validation / preview enforces column limit cleanly
    prev_wide = client.get(f"/api/v1/datasets/{wide_ds_id}/preview", headers=auth_headers)
    assert prev_wide.status_code == 400

    # Valid upload -> quarantine -> mapping -> approved zone -> run with idempotency
    csv_bytes = (
        b"case_id,activity,timestamp,queue,priority,created_at,due_at,resolved_at\n"
        b"INC-10,Ticket Created,2026-08-01T00:00:00Z,Service Desk,P2,2026-08-01T00:00:00Z,2026-08-01T06:00:00Z,2026-08-01T04:00:00Z\n"
        b"INC-10,Resolved,2026-08-01T04:00:00Z,Database Team,P2,2026-08-01T00:00:00Z,2026-08-01T06:00:00Z,2026-08-01T04:00:00Z\n"
    )
    up = client.post(
        f"/api/v1/workspaces/{ws_id}/datasets",
        headers={**auth_headers, "Idempotency-Key": "upload-key-1"},
        files={"file": ("events.csv", csv_bytes, "text/csv")},
    )
    assert up.status_code == 201
    assert up.json()["storage_zone"] == "quarantine"
    ds_id = up.json()["dataset_id"]
    ver_id = up.json()["dataset_version_id"]

    # Idempotent replay returns exact same dataset_id without duplicating
    up_replay = client.post(
        f"/api/v1/workspaces/{ws_id}/datasets",
        headers={**auth_headers, "Idempotency-Key": "upload-key-1"},
        files={"file": ("events.csv", csv_bytes, "text/csv")},
    )
    assert up_replay.status_code == 201
    assert up_replay.json()["dataset_id"] == ds_id

    # Save mapping -> promotes quarantine to approved immutable storage
    mapped = client.put(
        f"/api/v1/datasets/{ds_id}/mapping",
        headers=auth_headers,
        json={
            "case_id": "case_id",
            "activity": "activity",
            "timestamp": "timestamp",
            "queue": "queue",
            "priority": "priority",
            "created_at": "created_at",
            "due_at": "due_at",
            "resolved_at": "resolved_at",
            "timezone": "UTC",
            "confirm_activity_semantics": True,
            "confirm_timezone": True,
        },
    )
    assert mapped.status_code == 200
    assert mapped.json()["storage_zone"] == "approved"
    assert mapped.json()["mapping_version"] == 1

    # Optimistic concurrency conflict on stale mapping expected_version
    stale_map = client.put(
        f"/api/v1/datasets/{ds_id}/mapping",
        headers=auth_headers,
        json={
            "case_id": "case_id",
            "activity": "activity",
            "timestamp": "timestamp",
            "timezone": "UTC",
            "confirm_activity_semantics": True,
            "confirm_timezone": True,
            "expected_version": 99,
        },
    )
    assert stale_map.status_code == 409

    # Analysis run with Idempotency-Key + mismatch key 409
    r1 = client.post(
        "/api/v1/analysis-runs",
        headers={**auth_headers, "Idempotency-Key": "run-key-1", "X-Correlation-ID": "corr-run-1"},
        json={"dataset_version_id": ver_id},
    )
    assert r1.status_code == 202
    run_id = r1.json()["run_id"]
    assert r1.json()["status"] in {"succeeded", "succeeded_with_warnings"}

    r1_dup = client.post(
        "/api/v1/analysis-runs",
        headers={**auth_headers, "Idempotency-Key": "run-key-1"},
        json={"dataset_version_id": ver_id},
    )
    assert r1_dup.status_code == 202
    assert r1_dup.json()["run_id"] == run_id

    r1_mismatch = client.post(
        "/api/v1/analysis-runs",
        headers={**auth_headers, "Idempotency-Key": "run-key-1"},
        json={"dataset_version_id": ver_id, "filters": {"priority": "P1"}},
    )
    assert r1_mismatch.status_code == 409

    # Finding -> Improvement Action optimistic concurrency check
    finding = client.post(
        "/api/v1/findings",
        headers=auth_headers,
        json={"run_id": run_id, "title": "Ping-pong observation", "metric_id": "M06"},
    ).json()
    act = client.post(
        "/api/v1/improvement-actions",
        headers=auth_headers,
        json={"finding_id": finding["id"], "title": "Fix triage rules"},
    ).json()
    assert act["version"] == 1

    ok_patch = client.patch(
        f"/api/v1/improvement-actions/{act['id']}",
        headers={**auth_headers, "If-Match": '"1"'},
        json={"status": "reviewed", "reason": "Reviewed"},
    )
    assert ok_patch.status_code == 200
    assert ok_patch.json()["version"] == 2

    stale_patch = client.patch(
        f"/api/v1/improvement-actions/{act['id']}",
        headers={**auth_headers, "If-Match": '"1"'},
        json={"status": "approved"},
    )
    assert stale_patch.status_code == 409


def test_stale_run_recovery_and_retry(client, auth_headers, db_session):
    res = client.post("/api/v1/workspaces/demo-showcase", headers=auth_headers).json()
    ws_id = res["workspace_id"]
    base_run = client.get(f"/api/v1/analysis-runs/{res['baseline_run_id']}", headers=auth_headers).json()

    # Insert a simulated stale running job older than STALE_RUN_TIMEOUT_SECONDS
    stale = AnalysisRun(
        workspace_id=ws_id,
        dataset_version_id=base_run["dataset_version_id"],
        mapping_profile_id=base_run["manifest"]["mapping_profile_id"],
        status="processing",
        stage_label="loading_canonical",
        progress_pct=25,
        created_by="local-developer",
        started_at=datetime.now(timezone.utc) - timedelta(hours=2),
        heartbeat_at=datetime.now(timezone.utc) - timedelta(hours=2),
    )
    db_session.add(stale)
    db_session.commit()
    stale_id = stale.id

    rec = client.post(f"/api/v1/workspaces/{ws_id}/runs/recover-stale", headers=auth_headers)
    assert rec.status_code == 200
    assert rec.json()["recovered_count"] >= 1

    st_detail = client.get(f"/api/v1/analysis-runs/{stale_id}", headers=auth_headers).json()
    assert st_detail["status"] == "failed"
    assert st_detail["safe_error_code"] == "STALE_JOB_TIMEOUT"

    retried = client.post(f"/api/v1/analysis-runs/{stale_id}/retry", headers=auth_headers)
    assert retried.status_code == 200
    assert retried.json()["status"] in {"succeeded", "succeeded_with_warnings"}
