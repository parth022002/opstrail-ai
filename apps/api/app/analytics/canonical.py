from __future__ import annotations

import pandas as pd
from opstrail_analytics.normalization.canonical import (
    DATETIME_FIELDS,
    OPTIONAL,
    REQUIRED,
    deserialize_canonical_frame,
    serialize_canonical_frame,
)
from opstrail_analytics.normalization.canonical import to_canonical as _to_canonical

from app.core.config import settings


def to_canonical(frame: pd.DataFrame, mapping: dict) -> pd.DataFrame:
    return _to_canonical(
        frame,
        mapping,
        hmac_key=settings.CASE_ID_HMAC_KEY,
        max_field_length=min(settings.MAX_FIELD_LENGTH, 250),
    )


__all__ = [
    "REQUIRED",
    "OPTIONAL",
    "DATETIME_FIELDS",
    "to_canonical",
    "serialize_canonical_frame",
    "deserialize_canonical_frame",
]
