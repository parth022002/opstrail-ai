from __future__ import annotations

from typing import Any

import pandas as pd
from opstrail_analytics.evidence.comparison import (
    generate_candidate_investigations as _generate_candidate_investigations,
)
from opstrail_analytics.evidence.comparison import (
    run_segment_comparison as _run_segment_comparison,
)

from app.core.config import settings


def run_segment_comparison(
    events: pd.DataFrame,
    *,
    outcome_metric: str = "cycle_time_p90",
    dimension: str = "ping_pong",
    target_value: str | None = None,
    reference_value: str | None = None,
    filters: dict[str, Any] | None = None,
    min_n: int | None = None,
) -> dict:
    return _run_segment_comparison(
        events,
        outcome_metric=outcome_metric,
        dimension=dimension,
        target_value=target_value,
        reference_value=reference_value,
        filters=filters,
        min_n=min_n or settings.MIN_INVESTIGATION_SAMPLE_N,
    )


def generate_candidate_investigations(
    events: pd.DataFrame,
    filters: dict[str, Any] | None = None,
    min_n: int | None = None,
) -> list[dict]:
    return _generate_candidate_investigations(
        events,
        filters=filters,
        min_n=min_n or settings.MIN_INVESTIGATION_SAMPLE_N,
    )


__all__ = ["run_segment_comparison", "generate_candidate_investigations"]
