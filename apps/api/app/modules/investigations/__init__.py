"""Evidence-backed cohort investigation and bottleneck finding persistence."""

from app.db.models import Finding
from app.modules.investigation.engine import (
    generate_candidate_investigations,
    run_segment_comparison,
)

__all__ = ["Finding", "generate_candidate_investigations", "run_segment_comparison"]
