from __future__ import annotations

import pathlib
import tempfile

import duckdb
import pandas as pd


def _duckdb_connection() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(":memory:")
    con.execute("SET TimeZone='UTC'")
    return con


def query_activity_frequency_duckdb(events: pd.DataFrame, *, limit: int = 50) -> list[dict]:
    """Compute activity event and distinct-case counts deterministically via DuckDB SQL."""
    if events.empty:
        return []
    bounded_limit = max(1, min(int(limit), 500))
    con = _duckdb_connection()
    try:
        con.register("events", events)
        rows = con.execute(
            """
            SELECT
                activity,
                COUNT(*) AS event_count,
                COUNT(DISTINCT case_ref) AS case_count
            FROM events
            GROUP BY activity
            ORDER BY event_count DESC, activity ASC
            LIMIT ?
            """,
            [bounded_limit],
        ).fetchall()
    finally:
        con.close()
    return [
        {"activity": str(r[0]), "event_count": int(r[1]), "case_count": int(r[2])}
        for r in rows
    ]


def query_transition_counts_duckdb(events: pd.DataFrame, *, limit: int = 100) -> list[dict]:
    """Compute directly-follows transitions deterministically using DuckDB window functions."""
    if events.empty:
        return []
    bounded_limit = max(1, min(int(limit), 500))
    has_event_id = "event_id" in events.columns
    has_row_idx = "source_row_index" in events.columns
    order_parts = ["timestamp ASC"]
    if has_event_id:
        order_parts.append("event_id ASC")
    if has_row_idx:
        order_parts.append("source_row_index ASC")
    order_clause = ", ".join(order_parts)

    con = _duckdb_connection()
    try:
        con.register("events", events)
        rows = con.execute(
            f"""
            WITH ordered AS (
                SELECT
                    case_ref,
                    activity,
                    timestamp,
                    LEAD(activity) OVER (PARTITION BY case_ref ORDER BY {order_clause}) AS next_activity,
                    LEAD(timestamp) OVER (PARTITION BY case_ref ORDER BY {order_clause}) AS next_ts
                FROM events
            )
            SELECT
                activity AS source_activity,
                next_activity AS target_activity,
                COUNT(*) AS transition_count,
                ROUND(AVG(EXTRACT(EPOCH FROM (next_ts - timestamp)) / 3600.0), 4) AS mean_hours
            FROM ordered
            WHERE next_activity IS NOT NULL
            GROUP BY activity, next_activity
            ORDER BY transition_count DESC, source_activity ASC, target_activity ASC
            LIMIT ?
            """,
            [bounded_limit],
        ).fetchall()
    finally:
        con.close()
    return [
        {
            "source": str(r[0]),
            "target": str(r[1]),
            "count": int(r[2]),
            "mean_hours": float(r[3] or 0.0),
        }
        for r in rows
    ]


def query_filtered_case_summary_duckdb(
    events: pd.DataFrame,
    *,
    queue: str | None = None,
    priority: str | None = None,
    limit: int = 100,
) -> list[dict]:
    """Aggregate case-level durations and event counts safely with optional cohort filters."""
    if events.empty:
        return []
    bounded_limit = max(1, min(int(limit), 500))
    where_clauses: list[str] = []
    params: list = []

    if queue and "queue" in events.columns:
        where_clauses.append("queue = ?")
        params.append(str(queue))
    if priority and "priority" in events.columns:
        where_clauses.append("priority = ?")
        params.append(str(priority))

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    params.append(bounded_limit)

    con = _duckdb_connection()
    try:
        con.register("events", events)
        rows = con.execute(
            f"""
            SELECT
                case_ref,
                MIN(case_id_masked) AS case_id_masked,
                COUNT(*) AS event_count,
                MIN(timestamp) AS first_ts,
                MAX(timestamp) AS last_ts,
                ROUND(EXTRACT(EPOCH FROM (MAX(timestamp) - MIN(timestamp))) / 3600.0, 4) AS elapsed_hours
            FROM events
            {where_sql}
            GROUP BY case_ref
            ORDER BY elapsed_hours DESC, case_ref ASC
            LIMIT ?
            """,
            params,
        ).fetchall()
    finally:
        con.close()

    return [
        {
            "case_ref": str(r[0]),
            "case_id_masked": str(r[1]),
            "event_count": int(r[2]),
            "first_timestamp": r[3].isoformat() if hasattr(r[3], "isoformat") else str(r[3]),
            "last_timestamp": r[4].isoformat() if hasattr(r[4], "isoformat") else str(r[4]),
            "elapsed_hours": float(r[5] or 0.0),
        }
        for r in rows
    ]


def query_parquet_metadata_duckdb(parquet_bytes: bytes) -> dict:
    """Inspect canonical Parquet artifact row count and column schema using DuckDB."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        pq_path = (pathlib.Path(tmp_dir) / "artifact.parquet").as_posix()
        pathlib.Path(pq_path).write_bytes(parquet_bytes)
        con = _duckdb_connection()
        try:
            row_count = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{pq_path}')").fetchone()[0])
            desc = con.execute(f"DESCRIBE SELECT * FROM read_parquet('{pq_path}')").fetchall()
        finally:
            con.close()
    return {
        "row_count": row_count,
        "columns": [{"name": str(d[0]), "type": str(d[1])} for d in desc],
    }
