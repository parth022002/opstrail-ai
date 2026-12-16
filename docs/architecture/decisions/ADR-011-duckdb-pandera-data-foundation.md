# ADR-011: Pandera DataFrame Validation and DuckDB Analytical Engine

**Status:** Accepted  
**Date:** 2026-12-14  
**Context:** Baseline event-log validation implemented procedural checks directly in pandas and ran process metrics purely in Python memory. Additionally, on Python `3.15.1` on Windows, `pyarrow` currently skips installation via environment markers (`python_version < '3.15'`).

## Decision
1. Add **Pandera (`pandera==0.36.0`, MIT)** structural and domain schemas (`CanonicalEventLogSchema` + column checks) in `analytics/opstrail_analytics/ingestion/validation.py` alongside semantic event-log quality diagnostics (nulls, timezone ambiguity, duplicate timestamps, invalid ordering, cardinality outliers).
2. Add **DuckDB (`duckdb==2.0.1`, MIT)** in `analytics/opstrail_analytics/process_mining/duckdb_queries.py` to execute deterministic analytical SQL over canonical Parquet files (when `pyarrow` is available) or normalized `CSV.gz` fallback artifacts seamlessly without holding entire analytics queries in pure-Python loops.
3. Preserve strict rule: **no silent row deletion, timestamp imputation, or event reordering** during validation; normalized artifacts record provenance (`source_sha256`, `mapping_version`, `validation_version`) immutably.

## Consequences
- Malformed datasets receive reproducible schema-level errors and sample row references before analytics can run.
- DuckDB provides sub-second SQL aggregation across normalized datasets locally at zero cost and works seamlessly with both `.parquet` and `.csv.gz` on Python 3.15.
