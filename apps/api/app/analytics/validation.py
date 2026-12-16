from __future__ import annotations

import pandas as pd
from opstrail_analytics.ingestion.validation import VALIDATION_VERSION
from opstrail_analytics.ingestion.validation import validate_frame as _validate_frame

from app.core.config import settings


def validate_frame(frame: pd.DataFrame, mapping: dict) -> tuple[pd.DataFrame, dict]:
    return _validate_frame(
        frame,
        mapping,
        hmac_key=settings.CASE_ID_HMAC_KEY,
        max_field_length=min(settings.MAX_FIELD_LENGTH, 250),
    )


__all__ = ["VALIDATION_VERSION", "validate_frame"]
