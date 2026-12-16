# Starter metrics and semantic limitations

Only the following metrics are implemented in the current starter analytics module:

| Metric ID | Definition | Caveat |
|---|---|---|
| `case_count` | Distinct pseudonymous case references in the canonical event population | Depends on correct case ID mapping. |
| `event_count` | Number of valid canonical event rows | Invalid rows excluded during canonicalization are reported separately. |
| `cycle_time_p50_hours` | Median per-case elapsed time between last and first timestamp | Starter approximation; one-event cases are assigned zero elapsed time. |
| `cycle_time_p90_hours` | 90th percentile of the same case elapsed-time measure | Same limitations as P50. |
| `activity_count` | Number of distinct activity labels | Depends on user-confirmed activity semantics and aliases. |

This is not the full product KPI dictionary. SLA compliance, first response, assignment time, backlog age, throughput by calendar, reopens, handoffs and resource metrics must remain unavailable until source fields and definitions are confirmed. Do not infer SLA status from a target duration alone without due dates, calendars, pause rules and policy semantics.
