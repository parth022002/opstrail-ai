from app.core.config import settings


def test_demo_showcase_seeder_and_signed_export_flow(client, auth_headers):
    res = client.post("/api/v1/workspaces/demo-showcase", headers=auth_headers)
    assert res.status_code == 201
    data = res.json()
    ws_id = data["workspace_id"]
    base_run_id = data["baseline_run_id"]
    foll_run_id = data["followup_run_id"]

    # Overview reconciles
    ov = client.get(f"/api/v1/workspaces/{ws_id}/overview", headers=auth_headers).json()
    assert len(ov["datasets"]) == 2
    assert len(ov["runs"]) == 2
    assert all(r["status"] in {"succeeded", "succeeded_with_warnings"} for r in ov["runs"])
    assert len(ov["findings"]) >= 1
    assert len(ov["actions"]) >= 1

    # Metrics M01-M17 present
    metrics = client.get(f"/api/v1/analysis-runs/{base_run_id}/metrics", headers=auth_headers).json()
    m_ids = {m["metric_id"] for m in metrics}
    assert "M01" in m_ids and "M11" in m_ids and "M14" in m_ids

    # P1 Prediction, Simulation & AI remain gated (403) by default
    assert client.get(f"/api/v1/analysis-runs/{base_run_id}/prediction", headers=auth_headers).status_code == 403
    assert client.get(f"/api/v1/analysis-runs/{base_run_id}/simulations", headers=auth_headers).status_code == 403
    assert (
        client.post(
            "/api/v1/ai/ask",
            headers=auth_headers,
            json={"run_id": foll_run_id, "question": "What is the team ping-pong rate?"},
        ).status_code
        == 403
    )

    # PDF Export & signed URL download
    rep = client.post(
        "/api/v1/reports",
        headers=auth_headers,
        json={"run_id": base_run_id, "export_type": "analysis_pdf"},
    )
    assert rep.status_code == 202
    dl_url = rep.json()["download_url"]
    dl = client.get(dl_url, headers=auth_headers)
    assert dl.status_code == 200
    assert dl.content.startswith(b"%PDF")

    # Tampered token rejected
    bad_dl = client.get(dl_url[:-4] + "0000", headers=auth_headers)
    assert bad_dl.status_code == 403


def test_p1_endpoints_work_only_when_gates_enabled(client, auth_headers, monkeypatch):
    monkeypatch.setattr(settings, "FEATURE_DELAY_RISK", True)
    monkeypatch.setattr(settings, "FEATURE_SCENARIO_SIMULATION", True)
    monkeypatch.setattr(settings, "FEATURE_AI_ANALYST", True)

    res = client.post("/api/v1/workspaces/demo-showcase", headers=auth_headers)
    assert res.status_code == 201
    data = res.json()
    base_run_id = data["baseline_run_id"]
    foll_run_id = data["followup_run_id"]

    pred = client.get(f"/api/v1/analysis-runs/{base_run_id}/prediction", headers=auth_headers)
    assert pred.status_code == 200
    assert pred.json()["leakage_audit_passed"] is True
    assert len(pred.json()["queue_scores"]) > 0

    sims = client.get(f"/api/v1/analysis-runs/{base_run_id}/simulations", headers=auth_headers)
    assert sims.status_code == 200
    assert len(sims.json()) >= 1

    ai = client.post(
        "/api/v1/ai/ask",
        headers=auth_headers,
        json={"run_id": foll_run_id, "question": "What is the team ping-pong rate?"},
    )
    assert ai.status_code == 200
    assert ai.json()["numeric_validation_passed"] is True
