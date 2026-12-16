"""Deterministic synthetic IT incident event-log generator for OpsTrail AI.

Generates two clearly synthetic multi-period datasets:
1. data/samples/synthetic_incidents_baseline.csv (2026-07-01 .. 2026-09-30, 1,200 cases)
2. data/samples/synthetic_incidents_followup.csv (2026-10-01 .. 2026-11-30, 1,000 cases)

Zero real customer or personal data is included.
"""

from __future__ import annotations

import csv
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "data" / "samples"

FIELDNAMES = [
    "event_id",
    "case_id",
    "activity",
    "timestamp",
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
]

SLA_HOURS = {"P1": 4, "P2": 8, "P3": 24, "P4": 72}
CATEGORIES = ["Network", "Database", "Application", "Access", "Infrastructure"]
CATEGORY_QUEUE = {
    "Network": "Network Team",
    "Database": "Database Team",
    "Application": "Application Team",
    "Access": "Service Desk",
    "Infrastructure": "Platform Team",
}
CHANNELS = ["Portal", "Email", "Monitoring", "Phone"]
AGENTS = {
    "Service Desk": ["Agent-SD-01", "Agent-SD-02", "Agent-SD-03"],
    "Network Team": ["Eng-Net-01", "Eng-Net-02"],
    "Database Team": ["Eng-DB-01", "Eng-DB-02"],
    "Application Team": ["Eng-App-01", "Eng-App-02", "Eng-App-03"],
    "Platform Team": ["Eng-Plat-01", "Eng-Plat-02"],
}


def _iso(dt: datetime | None) -> str:
    if dt is None:
        return ""
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def generate_dataset(
    path: Path,
    *,
    seed: int,
    case_prefix: str,
    case_count: int,
    start_dt: datetime,
    end_dt: datetime,
    db_ping_pong_prob: float,
    net_ping_pong_prob: float,
    reopen_prob: float,
) -> dict[str, int]:
    rng = random.Random(seed)
    span_seconds = int((end_dt - start_dt).total_seconds())
    rows: list[dict[str, str]] = []
    event_seq = 1
    inst_seq = 1
    open_cases = 0
    ping_pong_cases = 0

    def add_event(
        case_id: str,
        activity: str,
        ts: datetime,
        lifecycle: str,
        inst_id: str,
        resource: str,
        queue: str,
        prev_queue: str,
        status: str,
        outcome: str,
        priority: str,
        category: str,
        channel: str,
        created_at: datetime,
        due_at: datetime,
        resolved_at: datetime | None,
        paused_min: int,
        sla_policy: str,
        calendar_id: str,
    ) -> None:
        nonlocal event_seq
        rows.append(
            {
                "event_id": f"{case_prefix}-E-{event_seq:06d}",
                "case_id": case_id,
                "activity": activity,
                "timestamp": _iso(ts),
                "lifecycle": lifecycle,
                "activity_instance_id": inst_id,
                "resource": resource,
                "queue": queue,
                "previous_queue": prev_queue,
                "status": status,
                "outcome": outcome,
                "priority": priority,
                "category": category,
                "channel": channel,
                "created_at": _iso(created_at),
                "due_at": _iso(due_at),
                "resolved_at": _iso(resolved_at),
                "sla_paused_minutes": str(paused_min),
                "sla_policy_id": sla_policy,
                "calendar_id": calendar_id,
            }
        )
        event_seq += 1

    def next_inst() -> str:
        nonlocal inst_seq
        val = f"ACT-{inst_seq:06d}"
        inst_seq += 1
        return val

    for idx in range(1, case_count + 1):
        case_id = f"{case_prefix}-{10000 + idx}"
        priority = rng.choices(["P1", "P2", "P3", "P4"], weights=[12, 28, 42, 18])[0]
        category = rng.choices(CATEGORIES, weights=[22, 24, 28, 14, 12])[0]
        channel = rng.choices(CHANNELS, weights=[42, 26, 18, 14])[0]
        sla_hours = SLA_HOURS[priority]
        sla_policy = f"ITSM-{priority}-STANDARD"
        calendar_id = "24x7" if priority in {"P1", "P2"} else "8x5-UTC"

        # Leave ~6% created near the end of the period as open cases
        is_recent_open = idx > int(case_count * 0.94)
        if is_recent_open:
            offset = span_seconds - rng.randint(1800, 72 * 3600)
        else:
            offset = rng.randint(0, max(3600, span_seconds - 72 * 3600))
        created_at = start_dt + timedelta(seconds=offset)
        due_at = created_at + timedelta(hours=sla_hours)

        is_cancelled = (not is_recent_open) and rng.random() < 0.02
        sd_agent = rng.choice(AGENTS["Service Desk"])
        target_queue = CATEGORY_QUEUE[category]
        paused_total = 0

        # Pre-simulate timeline before stamping resolved_at / outcome
        timeline: list[tuple] = []
        t = created_at

        # 1. Ticket Created
        timeline.append(("Ticket Created", t, "complete", next_inst(), channel, "Service Desk", "", "Open"))

        # 2. First Response
        t = t + timedelta(minutes=rng.randint(4, 35 if priority in {"P1", "P2"} else 90))
        timeline.append(("First Response", t, "complete", next_inst(), sd_agent, "Service Desk", "", "In Progress"))

        # 3. Assigned
        t = t + timedelta(minutes=rng.randint(8, 45 if priority == "P1" else 140))
        prev_q = "Service Desk"
        curr_q = target_queue
        curr_res = rng.choice(AGENTS[curr_q])
        if curr_q != prev_q:
            timeline.append(("Assigned", t, "complete", next_inst(), sd_agent, curr_q, prev_q, "In Progress"))
        else:
            timeline.append(("Assigned", t, "complete", next_inst(), sd_agent, curr_q, "", "In Progress"))

        if is_cancelled:
            t = t + timedelta(minutes=rng.randint(15, 90))
            timeline.append(("Closed", t, "complete", next_inst(), sd_agent, curr_q, "", "Cancelled"))
            outcome = "cancelled"
            resolved_at = None
        else:
            # 4. Work Started -> Work Completed
            t = t + timedelta(minutes=rng.randint(10, 120))
            work_inst = next_inst()
            timeline.append(("Work Started", t, "start", work_inst, curr_res, curr_q, "", "In Progress"))

            # Optional ping-pong loop
            did_ping_pong = False
            if curr_q == "Database Team" and rng.random() < db_ping_pong_prob:
                did_ping_pong = True
            elif curr_q == "Network Team" and rng.random() < net_ping_pong_prob:
                did_ping_pong = True

            if did_ping_pong:
                ping_pong_cases += 1
                t = t + timedelta(minutes=rng.randint(30, 110))
                timeline.append(("Work Completed", t, "complete", work_inst, curr_res, curr_q, "", "In Progress"))

                # Bounce to Platform Team
                bounce_q = "Platform Team"
                bounce_res = rng.choice(AGENTS[bounce_q])
                t = t + timedelta(minutes=rng.randint(45, 240))
                timeline.append(("Assigned", t, "complete", next_inst(), curr_res, bounce_q, curr_q, "In Progress"))

                bounce_inst = next_inst()
                t = t + timedelta(minutes=rng.randint(60, 360))
                timeline.append(("Work Started", t, "start", bounce_inst, bounce_res, bounce_q, "", "In Progress"))
                t = t + timedelta(minutes=rng.randint(40, 180))
                timeline.append(("Work Completed", t, "complete", bounce_inst, bounce_res, bounce_q, "", "In Progress"))

                # Return to original queue (ping-pong!)
                t = t + timedelta(minutes=rng.randint(90, 420))
                timeline.append(("Assigned", t, "complete", next_inst(), bounce_res, curr_q, bounce_q, "In Progress"))

                # Optional escalation due to bounce
                if rng.random() < 0.45:
                    t = t + timedelta(minutes=rng.randint(20, 90))
                    timeline.append(("Escalated", t, "complete", next_inst(), curr_res, curr_q, "", "Escalated"))

                work_inst = next_inst()
                t = t + timedelta(minutes=rng.randint(30, 150))
                timeline.append(("Work Started", t, "start", work_inst, curr_res, curr_q, "", "In Progress"))

            elif rng.random() < 0.08:
                # Normal escalation without ping-pong
                t = t + timedelta(minutes=rng.randint(25, 120))
                timeline.append(("Escalated", t, "complete", next_inst(), curr_res, curr_q, "", "Escalated"))

            # Optional Waiting for Customer
            if rng.random() < 0.24:
                wait_inst = next_inst()
                t = t + timedelta(minutes=rng.randint(15, 60))
                timeline.append(("Waiting for Customer", t, "start", wait_inst, curr_res, curr_q, "", "Pending Customer"))
                wait_mins = rng.randint(45, 600 if priority in {"P3", "P4"} else 180)
                paused_total += wait_mins
                t = t + timedelta(minutes=wait_mins)
                timeline.append(("Waiting for Customer", t, "complete", wait_inst, curr_res, curr_q, "", "In Progress"))

            if is_recent_open:
                open_cases += 1
                outcome = "open"
                resolved_at = None
                # Leave case open in Work Started or Waiting
            else:
                work_mins = rng.randint(20, 120 if priority in {"P1", "P2"} else 360)
                t = t + timedelta(minutes=work_mins)
                timeline.append(("Work Completed", t, "complete", work_inst, curr_res, curr_q, "", "In Progress"))

                t = t + timedelta(minutes=rng.randint(5, 30))
                timeline.append(("Resolved", t, "complete", next_inst(), curr_res, curr_q, "", "Resolved"))
                resolved_at = t

                # Optional Reopen loop
                if rng.random() < reopen_prob:
                    t = t + timedelta(minutes=rng.randint(45, 480))
                    timeline.append(("Reopened", t, "complete", next_inst(), channel, curr_q, "", "Reopened"))
                    re_inst = next_inst()
                    t = t + timedelta(minutes=rng.randint(20, 90))
                    timeline.append(("Work Started", t, "start", re_inst, curr_res, curr_q, "", "In Progress"))
                    t = t + timedelta(minutes=rng.randint(30, 180))
                    timeline.append(("Work Completed", t, "complete", re_inst, curr_res, curr_q, "", "In Progress"))
                    t = t + timedelta(minutes=rng.randint(5, 25))
                    timeline.append(("Resolved", t, "complete", next_inst(), curr_res, curr_q, "", "Resolved"))
                    resolved_at = t

                # Administrative Closure
                t = t + timedelta(minutes=rng.randint(30, 240))
                timeline.append(("Closed", t, "complete", next_inst(), "System", curr_q, "", "Closed"))
                outcome = "resolved"

        for act, ts, lc, iid, res, q, pq, st in timeline:
            add_event(
                case_id=case_id,
                activity=act,
                ts=ts,
                lifecycle=lc,
                inst_id=iid,
                resource=res,
                queue=q,
                prev_queue=pq,
                status=st,
                outcome=outcome,
                priority=priority,
                category=category,
                channel=channel,
                created_at=created_at,
                due_at=due_at,
                resolved_at=resolved_at,
                paused_min=paused_total,
                sla_policy=sla_policy,
                calendar_id=calendar_id,
            )

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)

    return {
        "cases": case_count,
        "events": len(rows),
        "open_cases": open_cases,
        "ping_pong_cases": ping_pong_cases,
    }


def main() -> None:
    baseline_stats = generate_dataset(
        OUT_DIR / "synthetic_incidents_baseline.csv",
        seed=20260701,
        case_prefix="INC-SYN-B",
        case_count=1200,
        start_dt=datetime(2026, 7, 1, 0, 0, tzinfo=timezone.utc),
        end_dt=datetime(2026, 9, 30, 23, 59, tzinfo=timezone.utc),
        db_ping_pong_prob=0.38,
        net_ping_pong_prob=0.22,
        reopen_prob=0.11,
    )
    followup_stats = generate_dataset(
        OUT_DIR / "synthetic_incidents_followup.csv",
        seed=20261001,
        case_prefix="INC-SYN-F",
        case_count=1000,
        start_dt=datetime(2026, 10, 1, 0, 0, tzinfo=timezone.utc),
        end_dt=datetime(2026, 11, 30, 23, 59, tzinfo=timezone.utc),
        db_ping_pong_prob=0.10,
        net_ping_pong_prob=0.14,
        reopen_prob=0.07,
    )
    print("Baseline:", baseline_stats)
    print("Follow-up:", followup_stats)


if __name__ == "__main__":
    main()
