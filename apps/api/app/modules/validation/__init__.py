"""Validation and data readiness boundary wrapping opstrail_analytics.ingestion."""

from app.analytics.validation import VALIDATION_VERSION, validate_frame

__all__ = ["VALIDATION_VERSION", "validate_frame"]
