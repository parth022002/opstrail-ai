# Dependency and data licensing review

- **PM4Py (`AGPL-3.0-or-later`) Removed from Repository Dependencies:** As approved in Phase 0, the optional `[xes]` extra (`pm4py==2.7.23.12`) has been **removed** from `apps/api/pyproject.toml` and `apps/api/Dockerfile`. IEEE 1849 XES event logs are parsed natively using **`defusedxml` (`PSFL`)** with XXE/DTD blocking, keeping the codebase completely free of AGPL-3.0 obligations.
- Remaining database driver `psycopg` / `psycopg-binary` (`LGPL-3.0-only`) and weak file-level `MPL-2.0` packages (`certifi`, `meteorjson`) are documented in [`docs/licensing/THIRD_PARTY_NOTICES.md`](./licensing/THIRD_PARTY_NOTICES.md) and [`docs/licensing/license-inventory.json`](./licensing/license-inventory.json).
- Synthetic event-log labels remain visible in public demos and portfolio materials.
