# ADR-005: Immutable Dataset/Run Lineage & Analytics Reproducibility

- **Status:** Accepted
- **Date:** 2026-12-13

## Context
Process intelligence insights lose credibility if numbers diverge across UI views, API endpoints, and PDF/CSV exports, or if later edits alter historical evidence or invent SLA breaches without policy metadata.

## Decision
1. **Immutable Dataset Versions:** Every upload or correction produces a new `DatasetVersion` (`version_number`, SHA-256 checksum, byte size, `date_range_start/end`, `is_synthetic`, explicit `mapping_profile_id`, readiness status).
2. **Reproducibility Manifest & Signature:** Every `AnalysisRun` persists `dataset_version_id`, `mapping_profile_id`, `mapping_version`, `validation_version`, `metric_version`, `analytics_package_version`, `timezone`, `filters_json`, `run_signature`, and `output_sha256`.
3. **Versioned Central Metric Contracts:** Dashboard, API, investigations, intervention reviews, and PDF/CSV exports query the single `METRIC_DEFINITIONS` registry in `opstrail_analytics.metrics`.
4. **Epistemic Value Distinction:** API schemas and Angular UI badges explicitly label values as **Observed**, **Computed**, **Predicted** (P1), **Simulated estimate** (P1), or **Recommended action**.
5. **SLA Guardrail:** SLA breach metrics and predictions remain `"not_applicable"` / `"unavailable"` unless `due_at`, priority, calendar/business-hour rules, and pause semantics are validated in the dataset.
6. **Deterministic Fixtures & Golden Tests:** Analytics regression tests run deterministic fixtures verifying record accounting, event-ordering tie-breakers, DFG counts, variant shares, and KPI calculations within tolerance.

## Consequences
- Guarantees deterministic replay for any historical run and full evidence lineage from findings back to `case_ref`, source row index, and dataset version.
