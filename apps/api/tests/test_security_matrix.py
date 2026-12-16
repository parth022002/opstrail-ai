import logging

from app.services.audit import RedactingLogFilter
from app.services.event_reader import read_source


def test_security_matrix_t01_to_t08_and_deletion(client, auth_headers):
    # T-01: Unauthenticated API call fails closed
    assert client.get("/api/v1/workspaces").status_code == 401

    # Owner creates workspace
    ws = client.post("/api/v1/workspaces", headers=auth_headers, json={"name": "Sec Workspace"}).json()
    ws_id = ws["id"]

    # Add a viewer member and test T-03 (Viewer denied upload/action mutations)
    add_v = client.post(
        f"/api/v1/workspaces/{ws_id}/members",
        headers=auth_headers,
        json={"user_id": "demo-viewer", "role": "viewer"},
    )
    assert add_v.status_code == 201
    viewer_headers = {**auth_headers, "X-Demo-Role": "viewer"}

    csv_bytes = b"case_id,activity,timestamp\nINC-1,Ticket Created,2026-08-01T00:00:00Z\nINC-1,Resolved,2026-08-01T02:00:00Z\n"
    denied_upload = client.post(
        f"/api/v1/workspaces/{ws_id}/datasets",
        headers=viewer_headers,
        files={"file": ("test.csv", csv_bytes, "text/csv")},
    )
    assert denied_upload.status_code == 403

    # T-08: Filename path traversal stays metadata only
    up = client.post(
        f"/api/v1/workspaces/{ws_id}/datasets",
        headers=auth_headers,
        files={"file": ("../../etc/passwd.csv", csv_bytes, "text/csv")},
    )
    assert up.status_code == 201
    ds_id = up.json()["dataset_id"]

    # T-02: Non-member (analyst in other tenant) gets 404
    other_headers = {**auth_headers, "X-Demo-Role": "analyst"}
    assert client.get(f"/api/v1/datasets/{ds_id}", headers=other_headers).status_code == 404

    # T-04: Removed member loses access immediately
    members = client.get(f"/api/v1/workspaces/{ws_id}/members", headers=auth_headers).json()
    viewer_member_id = next(m["id"] for m in members if m["user_id"] == "demo-viewer")
    assert client.delete(f"/api/v1/workspaces/{ws_id}/members/{viewer_member_id}", headers=auth_headers).status_code == 200
    assert client.get(f"/api/v1/workspaces/{ws_id}/overview", headers=viewer_headers).status_code == 404

    # T-12: Dataset deletion cleans storage and marks dataset deleted
    del_resp = client.delete(f"/api/v1/datasets/{ds_id}", headers=auth_headers)
    assert del_resp.status_code == 200
    assert client.get(f"/api/v1/datasets/{ds_id}", headers=auth_headers).status_code == 404


def test_xes_xxe_blocked_t06():
    xxe_payload = b"""<?xml version="1.0"?>
    <!DOCTYPE log [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>
    <log><trace><event><string key="concept:name" value="&xxe;"/></event></trace></log>
    """
    try:
        read_source(xxe_payload, "xes")
        raise AssertionError("XXE payload must be rejected")
    except ValueError as exc:
        assert "XXE" in str(exc) or "Unsafe XML" in str(exc)


def test_log_redaction_filter():
    flt = RedactingLogFilter()
    rec = logging.LogRecord("opstrail", logging.INFO, "", 0, "User %s sent Bearer secret-token-123", ("alice@example.com",), None)
    assert flt.filter(rec) is True
    assert "alice@example.com" not in str(rec.args)
    assert "secret-token-123" not in rec.msg
