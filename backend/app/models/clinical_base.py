"""Shared lifecycle constants and timestamp mixin for Phase 7B clinical models."""

from datetime import datetime

from sqlalchemy import DateTime, func
from sqlalchemy.orm import Mapped, mapped_column


CLINICAL_LIFECYCLE_STATES: tuple[str, ...] = (
    "unverified_pending_review",
    "source_supported",
    "clinically_reviewed",
    "approved_for_production",
    "deprecated_superseded",
)

LIFECYCLE_STATES_SQL = (
    "'unverified_pending_review', 'source_supported', "
    "'clinically_reviewed', 'approved_for_production', 'deprecated_superseded'"
)

REUSE_PERMISSION_STATES_SQL = (
    "'permitted', 'restricted_permission_required', 'prohibited', 'unverified'"
)


class ClinicalTimestampMixin:
    """UTC timestamp audit columns for clinical navigation infrastructure tables."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
