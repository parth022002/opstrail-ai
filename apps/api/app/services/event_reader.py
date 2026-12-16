from __future__ import annotations

import csv
import io
import json
import re
import tempfile
import zipfile
from pathlib import Path

import defusedxml.ElementTree as DefusedET
import duckdb
import pandas as pd
import yaml
from defusedxml.common import DefusedXmlException

from app.core.config import settings
from app.core.upload_security import safe_decompress_gzip, sniff_plain_format

BPI_2013_ALIASES = {
    "case_id": ["case:concept:name", "case_id", "incident_id", "ticket_id", "case"],
    "activity": ["concept:name", "activity", "event", "action", "status_transition"],
    "timestamp": ["time:timestamp", "timestamp", "event_time", "created_at", "when"],
    "event_id": ["event_id", "id", "activity_id"],
    "lifecycle": ["lifecycle:transition", "lifecycle", "transition"],
    "activity_instance_id": ["activity_instance_id", "instance_id", "case:activity_instance_id"],
    "resource": ["org:resource", "resource", "agent", "owner", "assigned_to"],
    "queue": ["org:group", "queue", "team", "assignment_group", "group"],
    "previous_queue": ["previous_queue", "prev_queue", "old_queue"],
    "priority": ["priority", "case:priority", "impact", "urgency"],
    "category": ["category", "case:category", "service", "product"],
    "channel": ["channel", "source", "contact_type"],
    "status": ["status", "case:status", "state"],
    "outcome": ["outcome", "resolution_code"],
    "created_at": ["created_at", "opened_at"],
    "due_at": ["due_at", "sla_due_at", "target_resolve_at"],
    "resolved_at": ["resolved_at", "closed_at"],
    "sla_paused_minutes": ["sla_paused_minutes", "paused_minutes"],
    "sla_policy_id": ["sla_policy_id", "sla_policy"],
    "calendar_id": ["calendar_id", "sla_calendar"],
}

KV_LOG_RE = re.compile(r'([A-Za-z0-9_.:-]+)=("[^"]*"|\'[^\']*\'|\S+)')


def _decode_text_bytes(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("Unable to decode text file using supported encodings (UTF-8, CP1252, Latin-1).")


def _validate_xes_xml_safety(data: bytes) -> None:
    """Block XXE, DTD declarations, and entity expansion bombs before XML parsing (T-06)."""
    if b"<!DOCTYPE" in data[:8192].upper() or b"<!ENTITY" in data[:8192].upper():
        raise ValueError("XML DTD/ENTITY declarations are forbidden in XML/XES uploads (XXE protection).")
    try:
        DefusedET.fromstring(data)
    except DefusedXmlException as exc:
        raise ValueError("Unsafe XML construct detected in upload.") from exc
    except Exception as exc:
        raise ValueError("Malformed XML structure.") from exc


def _enforce_frame_bounds(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty and len(frame.columns) == 0:
        raise ValueError("Uploaded file contains no tabular event columns or rows.")
    if len(frame.columns) > settings.MAX_UPLOAD_COLUMNS:
        raise ValueError(f"Column count exceeds configured limit of {settings.MAX_UPLOAD_COLUMNS} columns.")
    if len(frame) > settings.MAX_UPLOAD_ROWS:
        raise ValueError(f"Row count exceeds configured MVP cap of {settings.MAX_UPLOAD_ROWS:,} rows.")
    return frame


def _parse_kv_log_lines(text: str) -> pd.DataFrame | None:
    rows: list[dict[str, str]] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        pairs = KV_LOG_RE.findall(line)
        if len(pairs) < 2:
            return None
        row: dict[str, str] = {}
        for k, v in pairs:
            cleaned_val = v[1:-1] if len(v) >= 2 and v[0] in {'"', "'"} and v[-1] == v[0] else v
            row[k] = cleaned_val[: settings.MAX_FIELD_LENGTH]
        rows.append(row)
        if len(rows) > settings.MAX_UPLOAD_ROWS:
            raise ValueError(f"Row count exceeds configured MVP cap of {settings.MAX_UPLOAD_ROWS:,} rows.")
    return pd.DataFrame(rows) if rows else None


def _col_letters_to_index(ref: str) -> int:
    col_part = "".join(ch for ch in ref if ch.isalpha()).upper()
    idx = 0
    for ch in col_part:
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return max(0, idx - 1)


def _strip_ns(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _read_xlsx_bytes(data: bytes) -> pd.DataFrame:
    with zipfile.ZipFile(io.BytesIO(data), mode="r") as zf:
        names = set(zf.namelist())
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in names:
            ss_raw = zf.read("xl/sharedStrings.xml")
            _validate_xes_xml_safety(ss_raw)
            ss_root = DefusedET.fromstring(ss_raw)
            for si in ss_root:
                if _strip_ns(si.tag) == "si":
                    parts = [elem.text or "" for elem in si.iter() if _strip_ns(elem.tag) == "t"]
                    shared_strings.append("".join(parts)[: settings.MAX_FIELD_LENGTH])

        sheet_candidates = sorted(n for n in names if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"))
        if not sheet_candidates:
            raise ValueError("XLSX workbook contains no worksheet XML.")
        sheet_raw = zf.read(sheet_candidates[0])
        _validate_xes_xml_safety(sheet_raw)
        sheet_root = DefusedET.fromstring(sheet_raw)

    raw_rows: list[list[str]] = []
    max_cols = 0
    for elem in sheet_root.iter():
        if _strip_ns(elem.tag) != "row":
            continue
        row_cells: dict[int, str] = {}
        next_idx = 0
        for cell in elem:
            if _strip_ns(cell.tag) != "c":
                continue
            ref = cell.attrib.get("r", "")
            col_idx = _col_letters_to_index(ref) if ref else next_idx
            next_idx = col_idx + 1
            ctype = cell.attrib.get("t", "")
            val = ""
            if ctype == "inlineStr":
                parts = [sub.text or "" for sub in cell.iter() if _strip_ns(sub.tag) == "t"]
                val = "".join(parts)
            else:
                v_elem = next((sub for sub in cell if _strip_ns(sub.tag) == "v"), None)
                if v_elem is not None and v_elem.text is not None:
                    raw_val = v_elem.text
                    if ctype == "s":
                        try:
                            val = shared_strings[int(raw_val)]
                        except (ValueError, IndexError):
                            val = raw_val
                    elif ctype == "b":
                        val = "true" if raw_val == "1" else "false"
                    else:
                        val = raw_val
            row_cells[col_idx] = str(val)[: settings.MAX_FIELD_LENGTH]
            if col_idx + 1 > max_cols:
                max_cols = col_idx + 1
        if row_cells:
            arr = [""] * max_cols
            for k, v in row_cells.items():
                arr[k] = v
            raw_rows.append(arr)
            if len(raw_rows) > settings.MAX_UPLOAD_ROWS + 1:
                raise ValueError(f"Row count exceeds configured MVP cap of {settings.MAX_UPLOAD_ROWS:,} rows.")

    if len(raw_rows) < 2:
        raise ValueError("XLSX worksheet must contain a header row and at least one event row.")
    headers = [str(h or f"col_{i}").strip() for i, h in enumerate(raw_rows[0])]
    if len(headers) > settings.MAX_UPLOAD_COLUMNS:
        raise ValueError(f"Column count exceeds configured limit of {settings.MAX_UPLOAD_COLUMNS} columns.")
    padded_data = [r + [""] * (len(headers) - len(r)) if len(r) < len(headers) else r[: len(headers)] for r in raw_rows[1:]]
    return pd.DataFrame(padded_data, columns=headers)


def _read_xes_tree(root) -> pd.DataFrame:
    rows: list[dict[str, str]] = []
    for elem in root.iter():
        if _strip_ns(elem.tag) != "trace":
            continue
        trace_attrs: dict[str, str] = {}
        trace_events: list[dict[str, str]] = []
        for child in elem:
            cname = _strip_ns(child.tag)
            if cname == "event":
                ev_row = {f"case:{k}" if k in {"concept:name"} else k: v for k, v in trace_attrs.items()}
                for ev_child in child:
                    k = ev_child.attrib.get("key")
                    v = ev_child.attrib.get("value")
                    if k is not None and v is not None:
                        ev_row[k] = v[: settings.MAX_FIELD_LENGTH]
                trace_events.append(ev_row)
            else:
                k = child.attrib.get("key")
                v = child.attrib.get("value")
                if k is not None and v is not None:
                    trace_attrs[k] = v[: settings.MAX_FIELD_LENGTH]
        for ev in trace_events:
            rows.append(ev)
            if len(rows) > settings.MAX_UPLOAD_ROWS:
                raise ValueError(f"Event count exceeds configured cap of {settings.MAX_UPLOAD_ROWS:,} events.")
    frame = pd.DataFrame(rows)
    if frame.empty:
        raise ValueError("No <event> records found inside XES log.")
    return frame


def _read_generic_xml_tree(root) -> pd.DataFrame:
    # If root is an IEEE 1849 XES <log>, delegate cleanly
    if _strip_ns(root.tag).lower() == "log":
        return _read_xes_tree(root)

    rows: list[dict[str, str]] = []
    candidates = [child for child in root]
    for child in candidates:
        row: dict[str, str] = {}
        for ak, av in child.attrib.items():
            row[ak] = str(av)[: settings.MAX_FIELD_LENGTH]
        for sub in child:
            sk = _strip_ns(sub.tag)
            if sub.attrib.get("key") and sub.attrib.get("value") is not None:
                row[sub.attrib["key"]] = str(sub.attrib["value"])[: settings.MAX_FIELD_LENGTH]
            elif sub.text and sub.text.strip():
                row[sk] = sub.text.strip()[: settings.MAX_FIELD_LENGTH]
        if row:
            rows.append(row)
        if len(rows) > settings.MAX_UPLOAD_ROWS:
            raise ValueError(f"Row count exceeds configured MVP cap of {settings.MAX_UPLOAD_ROWS:,} rows.")
    if not rows:
        raise ValueError("No event rows found inside XML document.")
    return pd.DataFrame(rows)


def _records_to_frame(obj: object) -> pd.DataFrame:
    if isinstance(obj, dict):
        for key in ("events", "records", "rows", "data", "items", "incidents"):
            if isinstance(obj.get(key), list):
                obj = obj[key]
                break
        else:
            obj = [obj]
    if not isinstance(obj, list) or not obj:
        raise ValueError("Structured JSON/YAML upload must contain a non-empty list of event records.")
    if len(obj) > settings.MAX_UPLOAD_ROWS:
        raise ValueError(f"Row count exceeds configured MVP cap of {settings.MAX_UPLOAD_ROWS:,} rows.")
    return pd.json_normalize(obj)


def read_source(data: bytes, source_format: str, mapping: dict | None = None) -> pd.DataFrame:
    _ = mapping
    fmt = source_format.lower().lstrip(".")

    if fmt == "gz" or fmt.endswith(".gz"):
        inner = safe_decompress_gzip(data)
        inner_fmt = fmt[:-3] if fmt.endswith(".gz") and len(fmt) > 3 else sniff_plain_format(inner)
        return read_source(inner, inner_fmt)

    if fmt in {"csv", "tsv", "txt", "log"}:
        text = _decode_text_bytes(data)
        if fmt in {"txt", "log"} and "\n" in text and "=" in text[:1024]:
            kv_frame = _parse_kv_log_lines(text)
            if kv_frame is not None and len(kv_frame.columns) >= 2:
                return _enforce_frame_bounds(kv_frame)

        sep = "\t" if fmt == "tsv" else ","
        if fmt != "tsv":
            sample = text[:8192]
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
                sep = dialect.delimiter
            except csv.Error:
                sep = ","
        frame = pd.read_csv(
            io.StringIO(text),
            sep=sep,
            nrows=settings.MAX_UPLOAD_ROWS + 1,
            low_memory=False,
        )
        return _enforce_frame_bounds(frame)

    if fmt == "xlsx":
        return _enforce_frame_bounds(_read_xlsx_bytes(data))

    if fmt == "xes":
        _validate_xes_xml_safety(data)
        return _enforce_frame_bounds(_read_xes_tree(DefusedET.fromstring(data)))

    if fmt == "xml":
        _validate_xes_xml_safety(data)
        return _enforce_frame_bounds(_read_generic_xml_tree(DefusedET.fromstring(data)))

    if fmt == "json":
        text = _decode_text_bytes(data)
        parsed = json.loads(text)
        return _enforce_frame_bounds(_records_to_frame(parsed))

    if fmt in {"jsonl", "ndjson"}:
        text = _decode_text_bytes(data)
        items: list[dict] = []
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            item = json.loads(line)
            if isinstance(item, dict):
                items.append(item)
            if len(items) > settings.MAX_UPLOAD_ROWS:
                raise ValueError(f"Row count exceeds configured MVP cap of {settings.MAX_UPLOAD_ROWS:,} rows.")
        if not items:
            raise ValueError("No valid JSON objects found in JSONL/NDJSON upload.")
        return _enforce_frame_bounds(pd.json_normalize(items))

    if fmt == "parquet":
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".parquet", delete=False) as tf:
                tf.write(data)
                tmp_path = Path(tf.name)
            with duckdb.connect(database=":memory:") as conn:
                frame = conn.execute(
                    f"SELECT * FROM read_parquet(?) LIMIT {int(settings.MAX_UPLOAD_ROWS) + 1}",
                    [str(tmp_path)],
                ).df()
            return _enforce_frame_bounds(frame)
        finally:
            if tmp_path is not None:
                tmp_path.unlink(missing_ok=True)

    if fmt in {"yaml", "yml"}:
        text = _decode_text_bytes(data)
        parsed = yaml.safe_load(text)
        return _enforce_frame_bounds(_records_to_frame(parsed))

    raise ValueError(f"Unsupported source format '{fmt}'.")


def suggest_mapping(columns: list[str]) -> dict[str, str]:
    col_lower = {c.lower().strip(): c for c in columns}
    suggested: dict[str, str] = {}
    for target, candidates in BPI_2013_ALIASES.items():
        for cand in candidates:
            if cand in columns:
                suggested[target] = cand
                break
            if cand.lower() in col_lower:
                suggested[target] = col_lower[cand.lower()]
                break
    return suggested


def xes_default_mapping(columns: list[str]) -> dict[str, str]:
    return suggest_mapping(columns)


def inspect_source_preview(data: bytes, source_format: str, max_rows: int = 12) -> dict:
    frame = read_source(data, source_format)
    columns = [str(c) for c in frame.columns]
    suggested = suggest_mapping(columns)
    is_bpi2013_like = "case:concept:name" in columns and "org:group" in columns
    preview_df = frame.head(max_rows).fillna("").astype(str)
    rows = [
        {str(k): str(v)[:140] for k, v in rec.items()}
        for rec in preview_df.to_dict(orient="records")
    ]
    return {
        "columns": columns,
        "row_count": int(len(frame)),
        "suggested_mapping": suggested,
        "preset_detected": "bpi_2013" if is_bpi2013_like else f"standard_{source_format.lower()}",
        "sample_rows": rows,
    }
