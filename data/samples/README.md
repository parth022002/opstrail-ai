# Sample Data

All bundled files in this directory are **100% synthetic** and invented for local development, testing, and portfolio demonstrations. They contain no real customer, company, or personal data.

| File | Period | Cases | Events | Purpose |
|---|---|---|---|---|
| `synthetic_incident_events.csv` | Jan 2026 | 5 | 27 | Tiny smoke-test fixture |
| `synthetic_incidents_baseline.csv` | 2026-07-01 to 2026-09-30 | 1,200 | 10,304 | Full baseline IT incident + SLA dataset (includes ping-pong loops, wait-user pauses, escalations, reopens, and 72 open cases) |
| `synthetic_incidents_followup.csv` | 2026-10-01 to 2026-11-30 | 1,000 | 7,839 | Comparable post-intervention follow-up dataset showing reduced Database ↔ Platform ping-pong loops |

To regenerate the baseline and follow-up datasets deterministically:

```bash
python scripts/generate_synthetic_datasets.py
```

### Public Real-World Case Study (External)
For real process-path & inter-team movement case studies, OpsTrail AI includes a **BPI Challenge 2013** schema preset (`case:concept:name`, `concept:name`, `org:group`, `lifecycle:transition`, `time:timestamp`). Do not bundle BPI 2013 files without verifying reuse terms; cite DOI `10.4121/500573e6-accc-4b0c-9576-aa5468b10cee` and never blend BPI 2013 records with synthetic SLA values.
