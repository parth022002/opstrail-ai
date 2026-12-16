from __future__ import annotations

import hashlib
import hmac

import pandas as pd

REQUIRED = ("case_id", "activity", "timestamp")
OPTIONAL = (
    "event_id",
    "lifecycle",
    "activity_instance_id",
    "resource",
    "queue",
    "previous_queue",
    "status",
    "outcome",
    "priority",
    "category",
    "channel",
    "created_at",
    "due_at",
    "resolved_at",
    "sla_paused_minutes",
    "sla_policy_id",
    "calendar_id",
)
DATETIME_FIELDS = ("timestamp", "created_at", "due_at", "resolved_at")


def compute_case_ref(value: str, hmac_key: str) -> str:
    """Derive deterministic opaque HMAC-SHA256 case reference without storing raw IDs in outputs."""
    return hmac.new(hmac_key.encode("utf-8"), str(value).encode("utf-8"), hashlib.sha256).hexdigest()[:32]


def _mask_case_id(value: str) -> str:
    s = str(value).strip()
    if not s:
        return "CASE-REDACTED"
    if len(s) <= 4:
        return f"CASE-…{s}"
    return f"CASE-…{s[-4:]}"


def _parse_utc_series(series: pd.Series, timezone_name: str) -> pd.Series:
    parsed = pd.to_datetime(series, errors="coerce")
    try:
        if getattr(parsed.dt, "tz", None) is None:
            parsed = parsed.dt.tz_localize(timezone_name, ambiguous="NaT", nonexistent="NaT").dt.tz_convert("UTC")
        else:
            parsed = parsed.dt.tz_convert("UTC")
    except (AttributeError, TypeError, ValueError):
        parsed = pd.to_datetime(series, errors="coerce", utc=True)
    return parsed


def to_canonical(
    frame: pd.DataFrame,
    mapping: dict,
    *,
    hmac_key: str,
    max_field_length: int = 250,
) -> pd.DataFrame:
    """Normalize raw event dataframe to the canonical schema preserving lineage and deterministic order."""
    missing = [k for k in REQUIRED if not mapping.get(k)]
    if missing:
        raise ValueError(f"Missing required mappings: {', '.join(missing)}")

    exclusions = set(mapping.get("privacy_exclusions") or [])
    aliases: dict[str, str] = mapping.get("activity_aliases") or {}
    timezone_name = str(mapping.get("timezone") or "UTC")

    out = pd.DataFrame()
    out["source_row_index"] = range(1, len(frame) + 1)

    for canonical in REQUIRED + OPTIONAL:
        if canonical in exclusions:
            continue
        source = mapping.get(canonical)
        if source and source in frame.columns:
            out[canonical] = frame[source]

    if not all(c in out.columns for c in REQUIRED):
        raise ValueError("Required mapped fields are not present in the uploaded data")

    raw_case = out["case_id"].where(out["case_id"].notna(), "").astype(str).str.strip()
    raw_act = out["activity"].where(out["activity"].notna(), "").astype(str).str.strip()
    valid_mask = (raw_case.str.len() > 0) & (raw_act.str.len() > 0)
    out = out[valid_mask].copy()
    raw_case = raw_case[valid_mask]
    raw_act = raw_act[valid_mask]

    out["case_ref"] = raw_case.map(lambda v: compute_case_ref(v, hmac_key))
    out["case_id_masked"] = raw_case.map(_mask_case_id)
    out["source_activity"] = raw_act.str.slice(0, max_field_length)
    out["activity"] = out["source_activity"].map(lambda val: aliases.get(val, val)).str.slice(0, max_field_length)
    out["source_timezone"] = timezone_name

    for dt_col in DATETIME_FIELDS:
        if dt_col in out.columns:
            out[dt_col] = _parse_utc_series(out[dt_col], timezone_name)

    if "sla_paused_minutes" in out.columns:
        out["sla_paused_minutes"] = pd.to_numeric(out["sla_paused_minutes"], errors="coerce").fillna(0.0)

    if "resource" in out.columns:
        out["resource_ref"] = (
            out["resource"]
            .fillna("")
            .astype(str)
            .map(
                lambda value: hmac.new(
                    hmac_key.encode("utf-8"),
                    ("resource:" + value).encode("utf-8"),
                    hashlib.sha256,
                ).hexdigest()[:16]
                if value.strip()
                else ""
            )
        )
        out["resource"] = out["resource_ref"].map(lambda value: f"RESOURCE-{value[:8]}" if value else "")

    out = out.drop(columns=["case_id"], errors="ignore")
    out = out.dropna(subset=["timestamp"])
    out = out[out["activity"].str.len() > 0]

    for col in OPTIONAL:
        if col in DATETIME_FIELDS or col == "sla_paused_minutes":
            continue
        if col in out.columns:
            out[col] = out[col].fillna("").astype(str).str.strip().str.slice(0, max_field_length)

    sort_cols = ["case_ref", "timestamp"]
    if "event_id" in out.columns:
        sort_cols.append("event_id")
    sort_cols.append("source_row_index")
    out = out.sort_values(sort_cols, kind="stable").reset_index(drop=True)
    return out


def serialize_canonical_frame(df: pd.DataFrame) -> tuple[bytes, str]:
    """Serialize canonical event frame to columnar Parquet via PyArrow or DuckDB (CSV.gz fallback)."""
    import io
    import pathlib
    import tempfile

    try:
        import pyarrow  # noqa: F401

        buf = io.BytesIO()
        df.to_parquet(buf, index=False)
        return buf.getvalue(), "canonical.parquet"
    except ImportError:
        pass

    try:
        import duckdb

        with tempfile.TemporaryDirectory() as tmp_dir:
            pq_path = (pathlib.Path(tmp_dir) / "canonical.parquet").as_posix()
            con = duckdb.connect(":memory:")
            try:
                con.execute("SET TimeZone='UTC'")
                con.register("canonical_df", df)
                con.execute(f"COPY canonical_df TO '{pq_path}' (FORMAT PARQUET)")
            finally:
                con.close()
            return pathlib.Path(pq_path).read_bytes(), "canonical.parquet"
    except (ImportError, OSError, RuntimeError, ValueError):
        buf = io.BytesIO()
        df.to_csv(buf, index=False, compression="gzip", date_format="%Y-%m-%dT%H:%M:%S.%fZ")
        return buf.getvalue(), "canonical.csv.gz"


def deserialize_canonical_frame(data: bytes, object_key: str) -> pd.DataFrame:
    """Deserialize canonical event frame from Parquet (PyArrow or DuckDB) or gzipped CSV."""
    import io
    import pathlib
    import tempfile

    if object_key.endswith(".parquet"):
        try:
            df = pd.read_parquet(io.BytesIO(data))
        except ImportError:
            import duckdb

            with tempfile.TemporaryDirectory() as tmp_dir:
                pq_path = (pathlib.Path(tmp_dir) / "canonical.parquet").as_posix()
                pathlib.Path(pq_path).write_bytes(data)
                con = duckdb.connect(":memory:")
                try:
                    con.execute("SET TimeZone='UTC'")
                    df = con.execute(f"SELECT * FROM read_parquet('{pq_path}')").df()
                finally:
                    con.close()
        for col in DATETIME_FIELDS:
            if col in df.columns:
                df[col] = pd.to_datetime(df[col], errors="coerce", utc=True)
        for col in OPTIONAL:
            if col not in DATETIME_FIELDS and col != "sla_paused_minutes" and col in df.columns:
                df[col] = df[col].fillna("").astype(str)
        return df

    df = pd.read_csv(io.BytesIO(data), compression="gzip", low_memory=False)
    for col in DATETIME_FIELDS:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce", utc=True)
    for col in OPTIONAL:
        if col not in DATETIME_FIELDS and col != "sla_paused_minutes" and col in df.columns:
            df[col] = df[col].fillna("").astype(str)
    return df
