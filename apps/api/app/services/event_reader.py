from __future__ import annotations

import csv
from io import StringIO

import defusedxml.ElementTree as DefusedET
import pandas as pd

from app.core.config import settings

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


def _decode_csv_bytes(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("Unable to decode CSV file using supported encodings (UTF-8, CP1252, Latin-1).")


def _validate_xes_xml_safety(data: bytes) -> None:
    """Block XXE, DTD declarations, and entity expansion bombs before handing bytes to PM4Py (T-06)."""
    if b"<!DOCTYPE" in data[:8192].upper() or b"<!ENTITY" in data[:8192].upper():
        raise ValueError("XML DTD/ENTITY declarations are forbidden in XES uploads (XXE protection).")
    try:
        DefusedET.fromstring(data)
    except DefusedET.DefusedXmlException as exc:
        raise ValueError("Unsafe XML construct detected in XES upload.") from exc
    except Exception as exc:
        raise ValueError("Malformed XES XML structure.") from exc


def read_source(data: bytes, source_format: str, mapping: dict | None = None) -> pd.DataFrame:
    fmt = source_format.lower().lstrip(".")
    if fmt == "csv":
        text = _decode_csv_bytes(data)
        sample = text[:8192]
        sep = ","
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
            sep = dialect.delimiter
        except csv.Error:
            sep = ","
        frame = pd.read_csv(
            StringIO(text),
            sep=sep,
            nrows=settings.MAX_UPLOAD_ROWS + 1,
            low_memory=False,
        )
        if len(frame.columns) > settings.MAX_UPLOAD_COLUMNS:
            raise ValueError(f"Column count exceeds configured limit of {settings.MAX_UPLOAD_COLUMNS} columns.")
        if len(frame) > settings.MAX_UPLOAD_ROWS:
            raise ValueError(f"Row count exceeds configured MVP cap of {settings.MAX_UPLOAD_ROWS:,} rows.")
        return frame

    if fmt == "xes":
        _validate_xes_xml_safety(data)
        root = DefusedET.fromstring(data)
        rows: list[dict[str, str]] = []

        def _strip_ns(tag: str) -> str:
            return tag.rsplit("}", 1)[-1] if "}" in tag else tag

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
        if len(frame.columns) > settings.MAX_UPLOAD_COLUMNS:
            raise ValueError(f"Column count exceeds configured limit of {settings.MAX_UPLOAD_COLUMNS} columns.")
        return frame

    raise ValueError("Unsupported source format")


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
    # Truncate preview cells safely
    rows = [
        {str(k): str(v)[:140] for k, v in rec.items()}
        for rec in preview_df.to_dict(orient="records")
    ]
    return {
        "columns": columns,
        "row_count": int(len(frame)),
        "suggested_mapping": suggested,
        "preset_detected": "bpi_2013" if is_bpi2013_like else "standard_itsm_csv",
        "sample_rows": rows,
    }
