"""Gated P1 Scenario Analysis: Level 1 Arithmetic What-If & Level 2 SimPy Discrete-Event Queue Simulation."""

from __future__ import annotations

import random
from typing import Any

import numpy as np
import pandas as pd
import simpy

from app.modules.metrics.calculator import build_case_summaries


def _estimate_measured_inputs(events: pd.DataFrame, cases: pd.DataFrame) -> dict[str, Any]:
    t_min = events["timestamp"].min()
    t_max = events["timestamp"].max()
    horizon_hours = max(24.0, (t_max - t_min).total_seconds() / 3600.0)
    arrival_rate_per_hour = len(cases) / horizon_hours

    resolved = cases[cases["case_status"] == "resolved"]
    cyc = resolved["cycle_hours"].dropna()
    observed_p50 = float(cyc.median()) if len(cyc) else 0.0
    observed_p90 = float(cyc.quantile(0.90)) if len(cyc) else 0.0
    observed_ping_pong_prob = float(cases["ping_pong"].mean()) if "ping_pong" in cases.columns and len(cases) else 0.0

    # Measure queue-level work durations where lifecycle pairs or queue spells exist
    queue_counts = cases["primary_queue"].value_counts().to_dict() if "primary_queue" in cases.columns else {"Default": len(cases)}
    # Mean active service time estimate (clipped realistic bounds)
    mean_service_hours = max(0.5, min(6.0, observed_p50 * 0.35 if observed_p50 else 1.5))

    return {
        "horizon_hours": round(horizon_hours, 1),
        "observed_cases": int(len(cases)),
        "arrival_rate_per_hour": round(arrival_rate_per_hour, 4),
        "observed_p50_hours": round(observed_p50, 2),
        "observed_p90_hours": round(observed_p90, 2),
        "observed_ping_pong_prob": round(observed_ping_pong_prob, 4),
        "estimated_mean_service_hours": round(mean_service_hours, 2),
        "queue_shares": {str(k): round(int(v) / max(1, len(cases)), 3) for k, v in queue_counts.items() if str(k)},
    }


def _simulate_one_seed(
    *,
    seed: int,
    arrival_rate_per_hour: float,
    mean_service_hours: float,
    resolver_capacity: int,
    ping_pong_prob: float,
    sim_horizon_hours: float,
) -> tuple[float, float, float, int, int]:
    rng = random.Random(seed)
    env = simpy.Environment()
    resolvers = simpy.Resource(env, capacity=max(1, resolver_capacity))
    cycle_times: list[float] = []
    busy_time = 0.0
    started_cases = 0

    def handle_case():
        nonlocal busy_time
        arrival_t = env.now
        with resolvers.request() as req:
            yield req
            svc = rng.expovariate(1.0 / max(0.25, mean_service_hours))
            busy_time += svc
            yield env.timeout(svc)
        if rng.random() < ping_pong_prob:
            yield env.timeout(rng.uniform(1.0, 5.0))
            with resolvers.request() as req2:
                yield req2
                svc2 = rng.expovariate(1.0 / max(0.25, mean_service_hours * 0.85))
                busy_time += svc2
                yield env.timeout(svc2)
        cycle_times.append(env.now - arrival_t)

    def arrivals():
        nonlocal started_cases
        while env.now < sim_horizon_hours:
            inter_arrival = rng.expovariate(max(0.01, arrival_rate_per_hour))
            yield env.timeout(inter_arrival)
            if env.now >= sim_horizon_hours:
                break
            started_cases += 1
            env.process(handle_case())

    env.process(arrivals())
    env.run(until=sim_horizon_hours)

    arr = np.array(cycle_times, dtype=float) if cycle_times else np.array([0.0])
    util = min(100.0, (busy_time / (sim_horizon_hours * max(1, resolver_capacity))) * 100.0)
    return (
        float(np.median(arr)),
        float(np.percentile(arr, 90)),
        util,
        len(cycle_times),
        max(0, started_cases - len(cycle_times)),
    )


def _run_simpy_replications(
    *,
    arrival_rate_per_hour: float,
    mean_service_hours: float,
    resolver_capacity: int,
    ping_pong_prob: float,
    sim_horizon_hours: float = 720.0,
    seeds: tuple[int, ...] = (101, 202, 303, 404, 505),
) -> dict[str, Any]:
    rep_p50: list[float] = []
    rep_p90: list[float] = []
    rep_util: list[float] = []
    rep_completed: list[int] = []
    rep_backlog: list[int] = []

    for seed in seeds:
        p50, p90, util, comp, bklg = _simulate_one_seed(
            seed=seed,
            arrival_rate_per_hour=arrival_rate_per_hour,
            mean_service_hours=mean_service_hours,
            resolver_capacity=resolver_capacity,
            ping_pong_prob=ping_pong_prob,
            sim_horizon_hours=sim_horizon_hours,
        )
        rep_p50.append(p50)
        rep_p90.append(p90)
        rep_util.append(util)
        rep_completed.append(comp)
        rep_backlog.append(bklg)

    return {
        "median_cycle_hours": round(float(np.mean(rep_p50)), 2),
        "p90_cycle_hours": round(float(np.mean(rep_p90)), 2),
        "p90_sensitivity_min": round(float(np.min(rep_p90)), 2),
        "p90_sensitivity_max": round(float(np.max(rep_p90)), 2),
        "utilisation_pct": round(float(np.mean(rep_util)), 1),
        "completed_cases": int(round(float(np.mean(rep_completed)))),
        "end_backlog_cases": int(round(float(np.mean(rep_backlog)))),
    }


def run_scenario_simulation(
    events: pd.DataFrame,
    *,
    title: str = "Resolver capacity & ping-pong reduction scenario",
    resolver_capacity_baseline: int = 4,
    capacity_delta: int = 1,
    ping_pong_reduction_pct: float = 50.0,
    arrival_multiplier: float = 1.0,
    service_speedup_pct: float = 0.0,
) -> dict[str, Any]:
    cases = build_case_summaries(events)
    if cases.empty:
        return {"status": "blocked", "reason": "No canonical cases available for scenario inputs."}

    measured = _estimate_measured_inputs(events, cases)

    # Level 1 Arithmetic What-If
    pp_share = measured["observed_ping_pong_prob"]
    # Estimate arithmetic upper-bound impact from reducing ping-pong share
    arith_reduction_factor = 1.0 - (pp_share * (ping_pong_reduction_pct / 100.0) * 0.45) - (service_speedup_pct / 100.0) * 0.5
    arith_p50 = round(max(0.5, measured["observed_p50_hours"] * arith_reduction_factor), 2)
    arith_p90 = round(max(0.5, measured["observed_p90_hours"] * arith_reduction_factor), 2)

    # Level 2 SimPy Discrete-Event Queue Simulation (Baseline vs Scenario)
    base_sim = _run_simpy_replications(
        arrival_rate_per_hour=measured["arrival_rate_per_hour"],
        mean_service_hours=measured["estimated_mean_service_hours"],
        resolver_capacity=resolver_capacity_baseline,
        ping_pong_prob=measured["observed_ping_pong_prob"],
    )

    scen_capacity = max(1, resolver_capacity_baseline + capacity_delta)
    scen_pp = max(0.0, measured["observed_ping_pong_prob"] * (1.0 - ping_pong_reduction_pct / 100.0))
    scen_arrival = max(0.01, measured["arrival_rate_per_hour"] * arrival_multiplier)
    scen_service = max(0.25, measured["estimated_mean_service_hours"] * (1.0 - service_speedup_pct / 100.0))

    scen_sim = _run_simpy_replications(
        arrival_rate_per_hour=scen_arrival,
        mean_service_hours=scen_service,
        resolver_capacity=scen_capacity,
        ping_pong_prob=scen_pp,
    )

    # Calibration / backtest error against observed P50
    obs_p50 = max(0.1, measured["observed_p50_hours"])
    backtest_error_pct = round(abs(base_sim["median_cycle_hours"] - obs_p50) / obs_p50 * 100.0, 1)

    return {
        "status": "ready",
        "title": title,
        "output_label": "Simulated estimate",
        "simulation_level": "level2_simpy_queue",
        "inputs": {
            "measured_baseline": measured,
            "parameters": {
                "resolver_capacity_baseline": resolver_capacity_baseline,
                "capacity_delta": capacity_delta,
                "ping_pong_reduction_pct": ping_pong_reduction_pct,
                "arrival_multiplier": arrival_multiplier,
                "service_speedup_pct": service_speedup_pct,
                "sim_horizon_hours": 720.0,
                "seeds": [101, 202, 303, 404, 505],
            },
        },
        "assumptions": [
            "Poisson/exponential inter-arrival and service-time approximations over a 720-hour (30-day) simulation window.",
            "5 independent random-seed replications used to report P90 sensitivity range.",
            "This is a conditional 'what-if' experiment under stated capacity and routing parameters, not a guaranteed forecast.",
        ],
        "outputs": {
            "level1_arithmetic_what_if": {
                "formula": "observed_metric * (1 - ping_pong_share * reduction_pct * 0.45 - service_speedup_pct * 0.5)",
                "estimated_p50_hours": arith_p50,
                "estimated_p90_hours": arith_p90,
            },
            "level2_simpy_baseline": base_sim,
            "level2_simpy_scenario": scen_sim,
            "delta_p50_hours": round(scen_sim["median_cycle_hours"] - base_sim["median_cycle_hours"], 2),
            "delta_p90_hours": round(scen_sim["p90_cycle_hours"] - base_sim["p90_cycle_hours"], 2),
            "delta_backlog_cases": scen_sim["end_backlog_cases"] - base_sim["end_backlog_cases"],
        },
        "calibration": {
            "observed_p50_hours": measured["observed_p50_hours"],
            "simulated_baseline_p50_hours": base_sim["median_cycle_hours"],
            "backtest_relative_error_pct": backtest_error_pct,
        },
    }
