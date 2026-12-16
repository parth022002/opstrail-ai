from __future__ import annotations

import gzip
import io
import json
import tempfile
import zipfile
from pathlib import Path

import duckdb

SAMPLE_EVENTS = [
    {
        "case_id": "FMT-100",
        "activity": "Ticket Created",
        "timestamp": "2026-10-01T00:00:00Z",
        "queue": "Service Desk",
        "priority": "P2",
        "created_at": "2026-10-01T00:00:00Z",
        "resolved_at": "2026-10-01T03:00:00Z",
    },
    {
        "case_id": "FMT-100",
        "activity": "Resolved",
        "timestamp": "2026-10-01T03:00:00Z",
        "queue": "Service Desk",
        "priority": "P2",
        "created_at": "2026-10-01T00:00:00Z",
        "resolved_at": "2026-10-01T03:00:00Z",
    },
]


def _make_minimal_xlsx(include_vba: bool = False) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"></Types>',
        )
        zf.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>',
        )
        zf.writestr(
            "xl/worksheets/sheet1.xml",
            """<?xml version="1.0" encoding="UTF-8"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <sheetData>
    <row r="1">
      <c r="A1" t="inlineStr"><is><t>case_id</t></is></c>
      <c r="B1" t="inlineStr"><is><t>activity</t></is></c>
      <c r="C1" t="inlineStr"><is><t>timestamp</t></is></c>
      <c r="D1" t="inlineStr"><is><t>queue</t></is></c>
    </row>
    <row r="2">
      <c r="A2" t="inlineStr"><is><t>XLSX-1</t></is></c>
      <c r="B2" t="inlineStr"><is><t>Ticket Created</t></is></c>
      <c r="C2" t="inlineStr"><is><t>2026-10-01T00:00:00Z</t></is></c>
      <c r="D2" t="inlineStr"><is><t>Service Desk</t></is></c>
    </row>
    <row r="3">
      <c r="A3" t="inlineStr"><is><t>XLSX-1</t></is></c>
      <c r="B3" t="inlineStr"><is><t>Resolved</t></is></c>
      <c r="C3" t="inlineStr"><is><t>2026-10-01T04:00:00Z</t></is></c>
      <c r="D3" t="inlineStr"><is><t>Service Desk</t></is></c>
    </row>
  </sheetData>
</worksheet>""",
        )
        if include_vba:
            zf.writestr("xl/vbaProject.bin", b"FAKE_VBA_MACRO")
    return buf.getvalue()


def _make_parquet_bytes() -> bytes:
    with tempfile.NamedTemporaryFile(suffix=".parquet", delete=False) as tf:
        p = Path(tf.name)
    try:
        with duckdb.connect(":memory:") as conn:
            conn.execute(
                f"COPY (SELECT 'PQ-1' AS case_id, 'Ticket Created' AS activity, '2026-10-01T00:00:00Z' AS timestamp, 'Service Desk' AS queue "
                f"UNION ALL SELECT 'PQ-1', 'Resolved', '2026-10-01T05:00:00Z', 'Service Desk') TO '{p.as_posix()}' (FORMAT PARQUET)"
            )
        return p.read_bytes()
    finally:
        p.unlink(missing_ok=True)


def _upload_and_preview(client, auth_headers, ws_id: str, filename: str, payload: bytes, mime: str) -> str:
    up = client.post(
        f"/api/v1/workspaces/{ws_id}/datasets",
        headers=auth_headers,
        files={"file": (filename, payload, mime)},
    )
    assert up.status_code == 201, f"{filename} failed upload: {up.text}"
    ds_id = up.json()["dataset_id"]

    prev = client.get(f"/api/v1/datasets/{ds_id}/preview", headers=auth_headers)
    assert prev.status_code == 200, f"{filename} failed preview: {prev.text}"
    body = prev.json()
    assert body["row_count"] == 2
    assert "case_id" in body["columns"]
    assert body["suggested_mapping"].get("case_id") == "case_id"

    mapped = client.put(
        f"/api/v1/datasets/{ds_id}/mapping",
        headers=auth_headers,
        json={
            "case_id": "case_id",
            "activity": "activity",
            "timestamp": "timestamp",
            "queue": "queue",
            "timezone": "UTC",
            "confirm_timezone": True,
            "confirm_activity_semantics": True,
        },
    )
    assert mapped.status_code == 200, f"{filename} failed mapping: {mapped.text}"
    assert mapped.json()["storage_zone"] == "approved"
    return ds_id


def test_all_supported_event_log_formats_end_to_end(client, auth_headers):
    ws_id = client.post("/api/v1/workspaces", headers=auth_headers, json={"name": "MultiFormat WS"}).json()["id"]

    tsv_bytes = b"case_id\tactivity\ttimestamp\tqueue\nTSV-1\tTicket Created\t2026-10-01T00:00:00Z\tService Desk\nTSV-1\tResolved\t2026-10-01T02:00:00Z\tService Desk\n"
    _upload_and_preview(client, auth_headers, ws_id, "events.tsv", tsv_bytes, "text/tab-separated-values")

    log_bytes = (
        b'case_id=LOG-1 activity="Ticket Created" timestamp=2026-10-01T00:00:00Z queue="Service Desk"\n'
        b'case_id=LOG-1 activity="Resolved" timestamp=2026-10-01T03:00:00Z queue="Service Desk"\n'
    )
    _upload_and_preview(client, auth_headers, ws_id, "incidents.log", log_bytes, "text/plain")

    json_bytes = json.dumps({"events": SAMPLE_EVENTS}).encode("utf-8")
    _upload_and_preview(client, auth_headers, ws_id, "events.json", json_bytes, "application/json")

    ndjson_bytes = ("\n".join(json.dumps(r) for r in SAMPLE_EVENTS) + "\n").encode("utf-8")
    _upload_and_preview(client, auth_headers, ws_id, "events.ndjson", ndjson_bytes, "application/x-ndjson")

    yaml_bytes = (
        b"events:\n"
        b"  - case_id: YML-1\n    activity: Ticket Created\n    timestamp: 2026-10-01T00:00:00Z\n    queue: Service Desk\n"
        b"  - case_id: YML-1\n    activity: Resolved\n    timestamp: 2026-10-01T03:00:00Z\n    queue: Service Desk\n"
    )
    _upload_and_preview(client, auth_headers, ws_id, "events.yaml", yaml_bytes, "application/yaml")

    xml_bytes = b"""<?xml version="1.0"?>
<incidents>
  <incident><case_id>XML-1</case_id><activity>Ticket Created</activity><timestamp>2026-10-01T00:00:00Z</timestamp><queue>Service Desk</queue></incident>
  <incident><case_id>XML-1</case_id><activity>Resolved</activity><timestamp>2026-10-01T04:00:00Z</timestamp><queue>Service Desk</queue></incident>
</incidents>"""
    _upload_and_preview(client, auth_headers, ws_id, "events.xml", xml_bytes, "application/xml")

    xlsx_bytes = _make_minimal_xlsx(include_vba=False)
    _upload_and_preview(
        client,
        auth_headers,
        ws_id,
        "events.xlsx",
        xlsx_bytes,
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

    parquet_bytes = _make_parquet_bytes()
    _upload_and_preview(client, auth_headers, ws_id, "events.parquet", parquet_bytes, "application/octet-stream")

    gz_csv = gzip.compress(b"case_id,activity,timestamp,queue\nGZ-1,Ticket Created,2026-10-01T00:00:00Z,Service Desk\nGZ-1,Resolved,2026-10-01T02:00:00Z,Service Desk\n")
    _upload_and_preview(client, auth_headers, ws_id, "events.csv.gz", gz_csv, "application/gzip")


def test_malicious_macro_xxe_corrupt_parquet_and_exe_rejected(client, auth_headers):
    ws_id = client.post("/api/v1/workspaces", headers=auth_headers, json={"name": "SecFormats WS"}).json()["id"]

    # Macro-enabled XLSX rejected
    bad_xlsx = _make_minimal_xlsx(include_vba=True)
    r_vba = client.post(f"/api/v1/workspaces/{ws_id}/datasets", headers=auth_headers, files={"file": ("macro.xlsx", bad_xlsx, "application/octet-stream")})
    assert r_vba.status_code == 400

    # Corrupt parquet rejected
    r_pq = client.post(f"/api/v1/workspaces/{ws_id}/datasets", headers=auth_headers, files={"file": ("fake.parquet", b"NOT_PARQUET_BYTES", "application/octet-stream")})
    assert r_pq.status_code == 400

    # XXE XML rejected
    bad_xml = b'<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><incidents><incident><case_id>&xxe;</case_id></incident></incidents>'
    r_xml = client.post(f"/api/v1/workspaces/{ws_id}/datasets", headers=auth_headers, files={"file": ("xxe.xml", bad_xml, "application/xml")})
    assert r_xml.status_code == 400

    # Executable blocked even with allowed extension or unknown extension
    r_exe = client.post(f"/api/v1/workspaces/{ws_id}/datasets", headers=auth_headers, files={"file": ("payload.exe", b"MZbinary", "application/octet-stream")})
    assert r_exe.status_code == 400
    r_mz = client.post(f"/api/v1/workspaces/{ws_id}/datasets", headers=auth_headers, files={"file": ("disguised.csv", b"MZbinary", "text/csv")})
    assert r_mz.status_code == 400
